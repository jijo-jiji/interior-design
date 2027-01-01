# Visualizer models

These files are not kept in git. The visualizer works without them: the "Suggest
cabinets" button needs `wall_segment.onnx`, the "Tap" tool needs the `sam2` files,
and each hides itself when its files are missing.

| File | What it is | Where it comes from | Licence |
|---|---|---|---|
| `wall_segment.onnx` (9 MB) | MLCommons DeepLabV3+ MobileNetV2, ADE20K. Labels cabinets roughly. | Made by the phone app's `tool/fetch_wall_segmenter.py` (it writes `assets/models/wall_segment.onnx`; copy it here) | Apache 2.0, see `LICENSE-deeplab-ade20k.txt`. The ADE20K images' own terms for commercial use are not yet checked. |
| `sam2/vision_encoder.onnx` + `.onnx_data` (163 MB) | Meta SAM 2.1 hiera-small, image encoder | `https://huggingface.co/onnx-community/sam2.1-hiera-small-ONNX/tree/main/onnx` | Apache 2.0 (Meta's SAM 2.1 release) |
| `sam2/prompt_encoder_mask_decoder.onnx` + `.onnx_data` (21 MB) | SAM 2.1 prompt encoder and mask decoder | same repo | Apache 2.0 |

Paths can be changed with `VISUALIZE_SEGMENT_MODEL` and `VISUALIZE_SAM_DIR`.
