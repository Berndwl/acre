"""Native ctypes C-ABI binding to C:\\llamacpp\\bin\\llama.dll for Zero-Decode AST-Trie evaluation.

Executes true single-pass coupled tree decoding (`llama_decode`) on Gemma 4 E4B (262,144 vocab)
with:
1. Unified KV-cache (`cparams.kv_unified = True`) and zero-copy prefix sharing (`llama_memory_seq_cp`).
2. Topological RoPE / p-RoPE position assignment (`pos = L + depth`).
3. Multi-sequence lineage bitmasks (`n_seq_id`, `seq_id[][]`) in `llama_batch`.
4. Terminal Leaf-Elision (`M` active internal nodes instead of all tree nodes).
5. Thread-safe `llama_get_logits_ith(ctx, 0)` barrier (Issue #31158 fix).
6. Transactional KV-cache cleanup via `llama_memory_seq_rm(mem, -1, L, -1)`.
"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass
import os
from pathlib import Path
import struct
import time
from typing import Dict, List, Optional, Sequence, Tuple
import numpy as np

from trie_compiler import (
    CompiledASTTrie,
    build_compressed_trie,
    longest_common_token_prefix,
)
from dc_pmi_calibrator import (
    CandidateBranchScore,
    extract_trie_branch_logprobs,
    score_and_calibrate_candidates,
)

DEFAULT_LLAMA_BIN_DIR = Path(r"C:\llamacpp\bin")
DEFAULT_GEMMA4_MODEL_PATH = Path(
    r"C:\llamacpp\unsloth\models--unsloth--gemma-4-E4B-it-qat-GGUF\snapshots"
    r"\bbcd9d849c2541ecc2af7ef64b3c3c2c7aa14e96\gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf"
)


class _ModelParamsBuf(ctypes.Structure):
    _fields_ = [("data", ctypes.c_uint8 * 72)]


class _ContextParamsBuf(ctypes.Structure):
    _fields_ = [("data", ctypes.c_uint8 * 160)]


class _LlamaBatch(ctypes.Structure):
    _fields_ = [
        ("n_tokens", ctypes.c_int32),
        ("token", ctypes.POINTER(ctypes.c_int32)),
        ("embd", ctypes.POINTER(ctypes.c_float)),
        ("pos", ctypes.POINTER(ctypes.c_int32)),
        ("n_seq_id", ctypes.POINTER(ctypes.c_int32)),
        ("seq_id", ctypes.POINTER(ctypes.POINTER(ctypes.c_int32))),
        ("logits", ctypes.POINTER(ctypes.c_int8)),
    ]


@dataclass
class ZeroDecodeEvalTiming:
    prompt_tokens: int
    naive_tree_tokens: int
    compressed_trie_nodes: int
    active_batch_nodes_m: int
    elided_leaves: int
    token_reduction_ratio: float
    prompt_prefill_ms: float
    kv_seq_cp_ms: float
    tree_decode_ms: float
    logit_readout_ms: float
    total_ms: float


@dataclass
class ZeroDecodeTreeResult:
    candidates: List[CandidateBranchScore]
    timing: ZeroDecodeEvalTiming
    trie: CompiledASTTrie


class NativeLibLlamaZeroDecodeEngine:
    """Direct C-ABI binding to llama.dll for Zero-Decode Prefix-Trie evaluation."""

    def __init__(
        self,
        model_path: Path = DEFAULT_GEMMA4_MODEL_PATH,
        bin_dir: Path = DEFAULT_LLAMA_BIN_DIR,
        n_ctx: int = 2048,
        n_batch: int = 512,
        n_ubatch: int = 512,
        n_seq_max: int = 32,
        n_gpu_layers: int = 99,
        vocab_only: bool = False,
    ) -> None:
        self.model_path = Path(model_path)
        self.bin_dir = Path(bin_dir)
        self.n_ctx = n_ctx
        self.n_batch = n_batch
        self.n_ubatch = n_ubatch
        self.n_seq_max = n_seq_max
        self.n_gpu_layers = n_gpu_layers
        self.vocab_only = vocab_only

        self._lib = None
        self._ggml = None
        self._model = None
        self._ctx = None
        self._mem = None
        self._vocab = None
        self.n_vocab: int = 0
        self._bind_dlls()

    def _bind_dlls(self) -> None:
        if not self.bin_dir.is_dir():
            raise FileNotFoundError(f"llama.cpp bin directory not found at {self.bin_dir}")
        if hasattr(os, "add_dll_directory"):
            os.add_dll_directory(str(self.bin_dir))

        self._ggml = ctypes.CDLL(str(self.bin_dir / "ggml.dll"))
        self._ggml.ggml_backend_load_all_from_path.argtypes = [ctypes.c_char_p]
        self._ggml.ggml_backend_load_all_from_path.restype = None
        self._ggml.ggml_backend_load_all_from_path(str(self.bin_dir).encode("utf-8"))

        lib = ctypes.CDLL(str(self.bin_dir / "llama.dll"))
        lib.llama_backend_init.argtypes = []
        lib.llama_backend_init.restype = None
        lib.llama_backend_init()

        lib.llama_model_default_params.argtypes = []
        lib.llama_model_default_params.restype = _ModelParamsBuf
        lib.llama_context_default_params.argtypes = []
        lib.llama_context_default_params.restype = _ContextParamsBuf

        lib.llama_model_load_from_file.argtypes = [ctypes.c_char_p, _ModelParamsBuf]
        lib.llama_model_load_from_file.restype = ctypes.c_void_p
        lib.llama_init_from_model.argtypes = [ctypes.c_void_p, _ContextParamsBuf]
        lib.llama_init_from_model.restype = ctypes.c_void_p

        lib.llama_model_get_vocab.argtypes = [ctypes.c_void_p]
        lib.llama_model_get_vocab.restype = ctypes.c_void_p
        lib.llama_vocab_n_tokens.argtypes = [ctypes.c_void_p]
        lib.llama_vocab_n_tokens.restype = ctypes.c_int32

        lib.llama_tokenize.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.c_bool,
            ctypes.c_bool,
        ]
        lib.llama_tokenize.restype = ctypes.c_int32

        lib.llama_batch_init.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
        lib.llama_batch_init.restype = _LlamaBatch
        lib.llama_batch_free.argtypes = [_LlamaBatch]
        lib.llama_batch_free.restype = None

        lib.llama_decode.argtypes = [ctypes.c_void_p, _LlamaBatch]
        lib.llama_decode.restype = ctypes.c_int32
        lib.llama_get_logits_ith.argtypes = [ctypes.c_void_p, ctypes.c_int32]
        lib.llama_get_logits_ith.restype = ctypes.POINTER(ctypes.c_float)

        lib.llama_get_memory.argtypes = [ctypes.c_void_p]
        lib.llama_get_memory.restype = ctypes.c_void_p
        lib.llama_memory_clear.argtypes = [ctypes.c_void_p, ctypes.c_bool]
        lib.llama_memory_clear.restype = None
        lib.llama_memory_seq_cp.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
        ]
        lib.llama_memory_seq_cp.restype = None
        lib.llama_memory_seq_rm.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
        ]
        lib.llama_memory_seq_rm.restype = ctypes.c_bool

        lib.llama_free.argtypes = [ctypes.c_void_p]
        lib.llama_free.restype = None
        lib.llama_model_free.argtypes = [ctypes.c_void_p]
        lib.llama_model_free.restype = None

        self._lib = lib

    def load(self) -> None:
        if self._model is not None:
            return
        if not self.model_path.is_file():
            raise FileNotFoundError(f"Gemma 4 GGUF model not found at {self.model_path}")

        mp = self._lib.llama_model_default_params()
        if self.vocab_only:
            mp.data[64] = 1  # vocab_only = True
        else:
            struct.pack_into("<i", mp.data, 16, self.n_gpu_layers)

        self._model = self._lib.llama_model_load_from_file(str(self.model_path).encode("utf-8"), mp)
        if not self._model:
            raise RuntimeError(f"Failed to load model from {self.model_path}")

        self._vocab = self._lib.llama_model_get_vocab(self._model)
        self.n_vocab = int(self._lib.llama_vocab_n_tokens(self._vocab))

        if not self.vocab_only:
            cp = self._lib.llama_context_default_params()
            struct.pack_into("<IIII", cp.data, 0, self.n_ctx, self.n_batch, self.n_ubatch, self.n_seq_max)
            # Enable unified KV buffer (kv_unified = True) required for coupled multi-sequence Trie & SWA seq_cp
            cp.data[133] = 1
            cp.data[134] = 1
            self._ctx = self._lib.llama_init_from_model(self._model, cp)
            if not self._ctx:
                raise RuntimeError("Failed to initialize llama_context.")
            self._mem = self._lib.llama_get_memory(self._ctx)

    def tokenize(self, text: str, add_bos: bool = False, parse_special: bool = True) -> List[int]:
        self.load()
        raw = text.encode("utf-8")
        max_toks = max(256, len(raw) + 16)
        buf = (ctypes.c_int32 * max_toks)()
        n = self._lib.llama_tokenize(self._vocab, raw, len(raw), buf, max_toks, add_bos, parse_special)
        if n < 0:
            max_toks = -n + 16
            buf = (ctypes.c_int32 * max_toks)()
            n = self._lib.llama_tokenize(self._vocab, raw, len(raw), buf, max_toks, add_bos, parse_special)
        return [int(buf[i]) for i in range(n)]

    def evaluate_trie_zero_decode(
        self,
        trie: CompiledASTTrie,
        candidate_keys: Sequence[str],
        candidate_ids: Sequence[str],
        null_prior_log_likelihoods: Optional[Sequence[float]] = None,
        pmi_alpha: float = 1.0,
        inverse_temp_beta: float = 1.0,
    ) -> ZeroDecodeTreeResult:
        """Executes single-pass Zero-Decode evaluation of a compiled AST Prefix-Trie."""
        self.load()
        if self.vocab_only or not self._ctx:
            raise RuntimeError("Engine was initialized in vocab_only mode; cannot run llama_decode.")

        k_count = len(trie.candidate_paths)
        l_len = len(trie.shared_prompt_tokens)
        m_len = trie.active_batch_size_m

        t_start = time.perf_counter()

        # 1. Clear KV memory and run shared prompt prefill on seq_id = 0
        self._lib.llama_memory_clear(self._mem, True)
        p_batch = self._lib.llama_batch_init(l_len, 0, 1)
        try:
            p_batch.n_tokens = l_len
            for i, tok_id in enumerate(trie.shared_prompt_tokens):
                p_batch.token[i] = tok_id
                p_batch.pos[i] = i
                p_batch.n_seq_id[i] = 1
                p_batch.seq_id[i][0] = 0
                p_batch.logits[i] = 1 if (i == l_len - 1) else 0

            rc_p = self._lib.llama_decode(self._ctx, p_batch)
            if rc_p != 0:
                raise RuntimeError(f"llama_decode failed on shared prompt prefix with code {rc_p}.")
        finally:
            self._lib.llama_batch_free(p_batch)

        # Copy root logits (position L - 1) immediately before tree decode overwrites the logit buffer
        root_ptr = self._lib.llama_get_logits_ith(self._ctx, l_len - 1)
        root_logits = np.ctypeslib.as_array(root_ptr, shape=(self.n_vocab,)).copy()
        t_after_prompt = time.perf_counter()

        # 2. Zero-copy KV-cache prefix sharing across all K candidate sequences
        for k in range(1, k_count):
            self._lib.llama_memory_seq_cp(self._mem, 0, k, 0, l_len)
        t_after_cp = time.perf_counter()

        # 3. Coupled single-pass tree evaluation over M non-elided Trie nodes
        batch_node_logits: List[np.ndarray] = []
        if m_len > 0:
            t_batch = self._lib.llama_batch_init(max(1, m_len), 0, k_count)
            try:
                t_batch.n_tokens = m_len
                for node in trie.active_batch_nodes:
                    b_idx = node.batch_idx
                    t_batch.token[b_idx] = node.token_id
                    t_batch.pos[b_idx] = l_len + node.depth  # Exact topological RoPE depth
                    s_ids = node.seq_ids
                    t_batch.n_seq_id[b_idx] = len(s_ids)
                    for idx_s, s_val in enumerate(s_ids):
                        t_batch.seq_id[b_idx][idx_s] = s_val
                    t_batch.logits[b_idx] = 1

                rc_t = self._lib.llama_decode(self._ctx, t_batch)
                if rc_t != 0:
                    raise RuntimeError(f"llama_decode failed on coupled AST Trie with code {rc_t}.")

                t_after_tree = time.perf_counter()

                # Issue #31158 fix: Force synchronous output_reorder() on main thread first
                first_ptr = self._lib.llama_get_logits_ith(self._ctx, 0)
                # Fast zero-copy 2D view over the contiguous (M, n_vocab) float buffer
                mat_2d = np.ctypeslib.as_array(first_ptr, shape=(m_len, self.n_vocab))
                batch_node_logits = [mat_2d[i] for i in range(m_len)]
            finally:
                self._lib.llama_batch_free(t_batch)
                # Transactional O(1) KV-cache cleanup of tree nodes [L, inf)
                self._lib.llama_memory_seq_rm(self._mem, -1, l_len, -1)
        else:
            t_after_tree = time.perf_counter()

        # 4. Extract branch logprobs and compute DC-PMI calibrated posteriors
        raw_sums, step_traces = extract_trie_branch_logprobs(
            trie=trie,
            root_logits=root_logits,
            batch_node_logits=batch_node_logits,
        )
        scored = score_and_calibrate_candidates(
            candidate_keys=candidate_keys,
            candidate_ids=candidate_ids,
            raw_log_likelihoods=raw_sums,
            token_traces=step_traces,
            null_prior_log_likelihoods=null_prior_log_likelihoods,
            pmi_alpha=pmi_alpha,
            inverse_temp_beta=inverse_temp_beta,
        )
        t_end = time.perf_counter()

        timing = ZeroDecodeEvalTiming(
            prompt_tokens=l_len,
            naive_tree_tokens=trie.naive_total_tokens,
            compressed_trie_nodes=trie.compressed_total_nodes,
            active_batch_nodes_m=m_len,
            elided_leaves=trie.elided_leaf_count,
            token_reduction_ratio=trie.compression_ratio,
            prompt_prefill_ms=(t_after_prompt - t_start) * 1000.0,
            kv_seq_cp_ms=(t_after_cp - t_after_prompt) * 1000.0,
            tree_decode_ms=(t_after_tree - t_after_cp) * 1000.0,
            logit_readout_ms=(t_end - t_after_tree) * 1000.0,
            total_ms=(t_end - t_start) * 1000.0,
        )
        return ZeroDecodeTreeResult(candidates=scored, timing=timing, trie=trie)

    def evaluate_single_candidate_isolated(
        self,
        shared_prompt_tokens: Sequence[int],
        candidate_suffix_tokens: Sequence[int],
    ) -> Tuple[float, List[float]]:
        """Evaluates a single candidate sequence x || T_k in complete isolation.

        Used to verify mathematical and numerical equivalence against the coupled Trie pass:
        h_{u_i}^{(l)} in the coupled Trie must match isolated sequential evaluation up to FP associativity.
        """
        self.load()
        full_seq = list(shared_prompt_tokens) + list(candidate_suffix_tokens)
        l_len = len(shared_prompt_tokens)
        c_len = len(candidate_suffix_tokens)
        # Leaf-elision for single sequence: we only need logits at positions [L-1, L, ..., L + c_len - 2]
        eval_len = l_len + c_len - 1

        self._lib.llama_memory_clear(self._mem, True)
        batch = self._lib.llama_batch_init(eval_len, 0, 1)
        try:
            batch.n_tokens = eval_len
            for i in range(eval_len):
                batch.token[i] = full_seq[i]
                batch.pos[i] = i
                batch.n_seq_id[i] = 1
                batch.seq_id[i][0] = 0
                batch.logits[i] = 1 if i >= (l_len - 1) else 0

            rc = self._lib.llama_decode(self._ctx, batch)
            if rc != 0:
                raise RuntimeError(f"Isolated decode failed with code {rc}.")

            _ = self._lib.llama_get_logits_ith(self._ctx, l_len - 1)
            step_lps: List[float] = []
            for step_idx, target_tok in enumerate(candidate_suffix_tokens):
                pos_idx = (l_len - 1) + step_idx
                ptr = self._lib.llama_get_logits_ith(self._ctx, pos_idx)
                logits = np.ctypeslib.as_array(ptr, shape=(self.n_vocab,))
                max_v = float(np.max(logits))
                log_z = max_v + float(np.log(np.sum(np.exp(logits.astype(np.float64) - max_v))))
                step_lps.append(float(logits[target_tok]) - log_z)

            return sum(step_lps), step_lps
        finally:
            self._lib.llama_batch_free(batch)

    def close(self) -> None:
        if self._ctx is not None:
            self._lib.llama_free(self._ctx)
            self._ctx = None
            self._mem = None
        if self._model is not None:
            self._lib.llama_model_free(self._model)
            self._model = None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass
