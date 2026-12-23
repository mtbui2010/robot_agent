
# gpu_free.sh   (on the HOST, before every Isaac start) exit 0 when no other compute process holds the GPU.
# Only speaches and ollama may run beside Isaac: there is one GPU and one Isaac at a time. Anything else is
# named and left alone. GPU_SHARE=1 starts anyway; NVIDIA_SMI=<tool> replaces nvidia-smi (tests).
set -o pipefail
SMI=${NVIDIA_SMI:-nvidia-smi}
SHARED='speaches|ollama'
