# Build 435 — Local model performance, routing and resource budgets

Extend the existing owner/admin on-demand Ollama health-budget endpoint. Report
version/tags/ps request durations separately from text-generation speed.
On Windows only, read coarse NVIDIA GPU utilization and memory with a fixed
trusted installation location for nvidia-smi, a four-second process timeout,
no PATH search, shell, identifiers or process data. Missing/unsupported driver
metrics remain unknown. No dependency installation or changes to a running model.

Rank local installed model references for manual selection, preferring resident
models and smaller known artifacts, retaining a 2 GiB RAM review reserve.
Incomplete/ambiguous inventories, remote endpoints, unavailable RAM or resource
warnings suppress candidates. Artifact sizes are not peak memory, capabilities,
or an admission guarantee. No auto routing, downloads, inference, cloud fallback,
GPU allocations or service restarts. The existing explicit smoke test remains
separate. New advice expires after 90 seconds in the UI; no background requests.
Actual generation throughput, workload-specific routing and full hardware
acceptance remain separate, and the host GPU may not be the Ollama GPU.
