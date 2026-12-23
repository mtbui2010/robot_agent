





1. **Only permissive models (Apache-2.0 / MIT / BSD); AGPL is STRICTLY forbidden** (Ultralytics YOLO, FastSAM, YOLO-World).
   Check each model's actual license ("on HuggingFace" says nothing). Every manifest MUST declare `license`;
   the registry parser MUST reject anything outside the allowlist.
2. **Do NOT write your own inference engine.** All inference goes through **ONNX Runtime**.
3. **Do NOT pull Python into the runtime.** This is a lean Go binary for edge devices.
