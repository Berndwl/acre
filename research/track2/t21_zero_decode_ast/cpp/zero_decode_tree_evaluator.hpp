// zero_decode_tree_evaluator.hpp
// C++20 Reference Implementation for Zero-Decode AST Prefix-Trie Evaluation in libllama (llama.cpp)
// Track: research/track2/t21_zero_decode_ast (Direction #21 & H12 Follow-up)

#pragma once

#include "llama.h"
#include <vector>
#include <cstdint>
#include <cmath>
#include <algorithm>
#include <stdexcept>
#include <limits>

namespace acre::zero_decode {

constexpr size_t MAX_CANDIDATES = 32;

// 1. Exact Data Structure Specification for a Node in the AST Prefix-Trie
struct ASTTrieNode {
    llama_token token_id;               // Token-ID in the 262,144 Gemma 4 vocabulary
    int32_t     parent_node_idx;        // Index of parent in the Trie (-1 for direct children of prompt root x_{L-1})
    int32_t     depth;                  // Topological depth d(u) from root (0, 1, ...)
    uint32_t    seq_mask;               // 32-bit bitmask: bit k is 1 <=> candidate T_k passes through this node
    int32_t     batch_idx;              // Physical index in llama_batch (-1 if elided terminal leaf!)
    std::vector<int32_t> children_idxs; // Indices of child nodes in the Trie
};

// Evaluation result per Candidate AST T_k
struct CandidateEvaluation {
    int32_t candidate_id;               // Index k in [0, K-1]
    double  raw_log_likelihood;         // Exact sum: log P(T_k | x)
    double  dc_pmi_score;               // Calibrated: log P(T_k | x) - alpha * log P(T_k | x_null)
    double  posterior_prob;             // Normalized posterior probability P_cal(T_k | x)
    std::vector<double> token_logprobs; // Individual step log-probabilities along the path
};

class ZeroDecodeTreeEvaluator {
public:
    // Builds the compressed Prefix-Trie from K<=32 pre-tokenized candidate suffixes (after Exact-Token LCP)
    static void build_compressed_trie(
        const std::vector<std::vector<llama_token>>& candidates,
        std::vector<ASTTrieNode>& out_nodes,
        std::vector<std::vector<int32_t>>& out_candidate_paths
    ) {
        if (candidates.empty() || candidates.size() > MAX_CANDIDATES) {
            throw std::invalid_argument("Number of candidates must be in [1, 32].");
        }
        out_nodes.clear();
        out_candidate_paths.assign(candidates.size(), {});

        for (size_t k = 0; k < candidates.size(); ++k) {
            const auto& seq = candidates[k];
            if (seq.empty()) {
                throw std::invalid_argument("Candidate AST token sequence cannot be empty.");
            }
            int32_t current_parent = -1; // -1 represents the final prompt token x_{L-1}

            for (size_t d = 0; d < seq.size(); ++d) {
                llama_token tok = seq[d];
                int32_t found_idx = -1;

                if (current_parent == -1) {
                    for (size_t n = 0; n < out_nodes.size(); ++n) {
                        if (out_nodes[n].parent_node_idx == -1 && out_nodes[n].token_id == tok) {
                            found_idx = static_cast<int32_t>(n);
                            break;
                        }
                    }
                } else {
                    for (int32_t child_idx : out_nodes[current_parent].children_idxs) {
                        if (out_nodes[child_idx].token_id == tok) {
                            found_idx = child_idx;
                            break;
                        }
                    }
                }

                if (found_idx == -1) {
                    found_idx = static_cast<int32_t>(out_nodes.size());
                    ASTTrieNode node{};
                    node.token_id        = tok;
                    node.parent_node_idx = current_parent;
                    node.depth           = static_cast<int32_t>(d);
                    node.seq_mask        = (1u << k);
                    node.batch_idx       = -1;
                    out_nodes.push_back(node);

                    if (current_parent != -1) {
                        out_nodes[current_parent].children_idxs.push_back(found_idx);
                    }
                } else {
                    out_nodes[found_idx].seq_mask |= (1u << k);
                }

                out_candidate_paths[k].push_back(found_idx);
                current_parent = found_idx;
            }
        }
    }

    // Numerically stable Log-Sum-Exp over a 262,144 float logit vector
    static inline float compute_log_partition(const float* logits, int32_t n_vocab) {
        float max_logit = -std::numeric_limits<float>::infinity();
        for (int32_t v = 0; v < n_vocab; ++v) {
            if (logits[v] > max_logit) max_logit = logits[v];
        }
        double sum_exp = 0.0;
        for (int32_t v = 0; v < n_vocab; ++v) {
            sum_exp += std::exp(static_cast<double>(logits[v] - max_logit));
        }
        return static_cast<float>(max_logit + std::log(sum_exp));
    }

    // Executes the complete Zero-Decode tree evaluation in exactly 1 coupled tree decode pass
    // Note: Requires cparams.kv_unified = true on llama_context initialization!
    static std::vector<CandidateEvaluation> evaluate_candidates_zero_decode(
        llama_context* ctx,
        const llama_model* model,
        const std::vector<llama_token>& shared_prompt,
        const std::vector<std::vector<llama_token>>& candidates,
        const std::vector<double>& unconditional_priors,
        double pmi_alpha = 1.0,
        double inverse_temp_beta = 1.0
    ) {
        const size_t K = candidates.size();
        const int32_t L = static_cast<int32_t>(shared_prompt.size());
        const llama_vocab* vocab = llama_model_get_vocab(model);
        const int32_t n_vocab = llama_vocab_n_tokens(vocab);
        llama_memory_t mem = llama_get_memory(ctx);

        // 1. Build compressed Trie with topological ordering
        std::vector<ASTTrieNode> trie_nodes;
        std::vector<std::vector<int32_t>> candidate_paths;
        build_compressed_trie(candidates, trie_nodes, candidate_paths);

        // 2. Step A: Evaluate shared prompt prefix on seq_id = 0
        llama_memory_clear(mem, true);
        {
            llama_batch prompt_batch = llama_batch_init(L, /*embd=*/0, /*n_seq_max=*/1);
            prompt_batch.n_tokens = L;
            for (int32_t i = 0; i < L; ++i) {
                prompt_batch.token[i]     = shared_prompt[i];
                prompt_batch.pos[i]       = i;
                prompt_batch.n_seq_id[i]  = 1;
                prompt_batch.seq_id[i][0] = 0;
                prompt_batch.logits[i]    = (i == L - 1) ? 1 : 0;
            }
            if (llama_decode(ctx, prompt_batch) != 0) {
                llama_batch_free(prompt_batch);
                throw std::runtime_error("llama_decode failed on shared prompt prefix.");
            }
            llama_batch_free(prompt_batch);
        }

        // Save log-probabilities of root children (d = 0) from logits of x_{L-1}
        const float* root_logits = llama_get_logits_ith(ctx, L - 1);
        const float root_log_Z = compute_log_partition(root_logits, n_vocab);
        std::vector<float> root_transition_logprobs(trie_nodes.size(), 0.0f);
        for (size_t n = 0; n < trie_nodes.size(); ++n) {
            if (trie_nodes[n].parent_node_idx == -1) {
                root_transition_logprobs[n] = root_logits[trie_nodes[n].token_id] - root_log_Z;
            }
        }

        // 3. Zero-Allocation KV-Cache Prefix Sharing across all K sequence lanes
        for (size_t k = 1; k < K; ++k) {
            llama_memory_seq_cp(mem, /*src=*/0, /*dst=*/static_cast<llama_seq_id>(k), /*p0=*/0, /*p1=*/L);
        }

        // 4. Assign batch indices with Leaf-Elision: terminal leaves without children are omitted!
        int32_t M = 0;
        for (auto& node : trie_nodes) {
            if (!node.children_idxs.empty()) {
                node.batch_idx = M++;
            } else {
                node.batch_idx = -1; // Elided leaf: scored directly from its parent's logits!
            }
        }

        // 5. Step B: Construct coupled tree batch and execute exactly 1 llama_decode()
        std::vector<float> node_log_Z(M, 0.0f);
        llama_batch tree_batch = llama_batch_init(std::max<int32_t>(M, 1), /*embd=*/0, static_cast<int32_t>(K));

        if (M > 0) {
            tree_batch.n_tokens = M;
            for (const auto& node : trie_nodes) {
                if (node.batch_idx == -1) continue;

                const int32_t b_idx = node.batch_idx;
                tree_batch.token[b_idx] = node.token_id;
                tree_batch.pos[b_idx]   = L + node.depth; // Exact topological RoPE/p-RoPE depth

                int32_t seq_count = 0;
                for (size_t k = 0; k < K; ++k) {
                    if ((node.seq_mask >> k) & 1u) {
                        tree_batch.seq_id[b_idx][seq_count++] = static_cast<llama_seq_id>(k);
                    }
                }
                tree_batch.n_seq_id[b_idx] = seq_count;
                tree_batch.logits[b_idx]   = 1;
            }

            if (llama_decode(ctx, tree_batch) != 0) {
                llama_batch_free(tree_batch);
                throw std::runtime_error("llama_decode failed during Zero-Decode tree evaluation.");
            }

            // CRITICAL FIX FOR ISSUE #31158: Force synchronous output_reorder() on main thread
            // before parallel worker threads invoke llama_get_logits_ith()!
            (void)llama_get_logits_ith(ctx, 0);

            #pragma omp parallel for schedule(static)
            for (int32_t b_idx = 0; b_idx < M; ++b_idx) {
                const float* node_logits = llama_get_logits_ith(ctx, b_idx);
                node_log_Z[b_idx] = compute_log_partition(node_logits, n_vocab);
            }
        }

        // 6. Read out exact path log-likelihoods and apply DC-PMI calibration
        std::vector<CandidateEvaluation> results(K);
        double max_calibrated_logit = -std::numeric_limits<double>::infinity();

        for (size_t k = 0; k < K; ++k) {
            const auto& path = candidate_paths[k];
            CandidateEvaluation eval{};
            eval.candidate_id = static_cast<int32_t>(k);
            eval.raw_log_likelihood = 0.0;
            eval.token_logprobs.resize(path.size());

            for (size_t step = 0; step < path.size(); ++step) {
                const int32_t node_idx = path[step];
                const auto& node = trie_nodes[node_idx];
                double step_logprob = 0.0;

                if (node.parent_node_idx == -1) {
                    step_logprob = static_cast<double>(root_transition_logprobs[node_idx]);
                } else {
                    const int32_t parent_b_idx = trie_nodes[node.parent_node_idx].batch_idx;
                    const float* parent_logits = llama_get_logits_ith(ctx, parent_b_idx);
                    step_logprob = static_cast<double>(parent_logits[node.token_id] - node_log_Z[parent_b_idx]);
                }

                eval.token_logprobs[step] = step_logprob;
                eval.raw_log_likelihood += step_logprob;
            }

            const double prior_lp = (k < unconditional_priors.size()) ? unconditional_priors[k] : 0.0;
            eval.dc_pmi_score = eval.raw_log_likelihood - (pmi_alpha * prior_lp);

            const double scaled_score = inverse_temp_beta * eval.dc_pmi_score;
            if (scaled_score > max_calibrated_logit) {
                max_calibrated_logit = scaled_score;
            }
            results[k] = std::move(eval);
        }

        // 7. Compute calibrated posterior distribution P_cal(T_k | x)
        double sum_posterior = 0.0;
        for (size_t k = 0; k < K; ++k) {
            const double scaled_score = inverse_temp_beta * results[k].dc_pmi_score;
            results[k].posterior_prob = std::exp(scaled_score - max_calibrated_logit);
            sum_posterior += results[k].posterior_prob;
        }
        for (size_t k = 0; k < K; ++k) {
            results[k].posterior_prob /= sum_posterior;
        }

        // 8. Transactional KV-cache cleanup: remove all tree tokens from position L onwards
        llama_batch_free(tree_batch);
        llama_memory_seq_rm(mem, /*seq_id=*/-1, /*p0=*/L, /*p1=*/-1);

        return results;
    }
};

} // namespace acre::zero_decode
