# Perception Reliability

The vision adapter lazily loads official pretrained Torchvision MobileNet V3 Small weights and runs locally on CUDA when available, otherwise CPU. Failure to locate packages or weights is a blocker; the lab does not generate replacement accuracy.

The corruption smoke suite retains a clean generated reference and tests darkness, blur, low-resolution compression, occlusion, and rotation. Every classifier output remains a `VISION_MODEL_PROPOSAL`. V0 always trusts, V1 applies a fixed confidence threshold, and V3 applies context-specific trust and may request re-observation.

This generated smoke test checks routing behavior, not broad ImageNet accuracy. A public-image dataset should be pinned before externalizing claims. Detector confidence is not treated as calibration or truth.
