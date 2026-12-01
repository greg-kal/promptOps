# COFFE Linux host

COFFE instruction-count results are valid only when all measurements use one
Linux host with Docker, Python 3.10 or newer, and usable Linux performance
counters. Docker Desktop on the macOS workstation is not that host; its
load-only smoke result must not be presented as a runtime measurement.

## Large-input check on macOS

From the PromptOps root with Docker Desktop running and the pinned EvalPlus
image installed, run:

```bash
python3 -m scripts.coffe_stress --output-dir runs/coffe-humaneval-stress-v1
```

The runner verifies the frozen Qwen HumanEval+ artifacts, then matches tasks
by COFFE's upstream HumanEval ID and the original prompt hash. It draws 20
tasks with seed 0 from the matched pairs where both outputs passed EvalPlus.
The first run downloads the pinned COFFE function metadata and stress cases
to `.cache/coffe/` and verifies their hashes.

The runner writes `sample.json` before executing the cases in the restricted
EvalPlus container. Each case uses the same input expression and seed for
the COFFE reference and both saved solutions. Results use equality on JSON
values, which represents tuples as lists. Each attempt has a 10-second
wall-clock limit, including input construction and process startup. Results
in `results.json` separate passes, wrong answers, timeouts, execution errors,
and cases unscored because the reference failed. A task passes only when all
of its stress cases pass. Use a new output directory
to repeat the run. Report this as a large-input correctness check conditional
on both arms passing EvalPlus, with timeouts reported at the stated limit.
The completed run and its reference diagnosis are archived with the
[HumanEval+ results](../research/humaneval-scope-preflight.md#coffe-large-input-check).

## Official instruction-count evaluation

### Provision the target

Use a persistent Linux host rather than moving between machines during the
experiment. On an Ubuntu target, install the base tools first:

```bash
sudo apt-get update
sudo apt-get install -y git python3 python3-venv python3-pip linux-tools-common linux-tools-generic
```

Install Docker Engine using Docker's current
[Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/), then
grant the measurement account access to the daemon and start a new login
session:

```bash
sudo usermod -aG docker "$USER"
newgrp docker
```

Membership in the `docker` group is effectively root-level access to the host;
use a dedicated measurement account. COFFE needs access to CPU instruction
counters. Set the least-permissive temporary kernel setting that passes the
preflight, then record it with the run:

```bash
sudo sysctl -w kernel.perf_event_paranoid=1
```

This setting changes a host security boundary. Do not make it permanent unless
the host administrator approves it. A virtual machine must also expose hardware
performance counters; the preflight below is the deciding check.

COFFE's default runner uses host networking and a writable bind mount for its
workers. Treat the target as a dedicated measurement machine: do not place
credentials or unrelated data on it, and restrict network access after the
initial package/image build if the host administrator requires it.

### Install the pinned benchmark

In a separate, persistent workspace on the Linux host, clone COFFE under the
directory name `Coffe`, pin it to the revision already used by the loader, and
build its supplied image:

```bash
git clone https://github.com/JohnnyPeng18/Coffe.git
git -C Coffe checkout 7979acb4f2b11cba6c81f3149f64f14a7931955f
python3 -m venv .venv
. .venv/bin/activate
(cd Coffe && pip install .)
docker build -t coffe Coffe
coffe init -d "$PWD/Coffe/datasets" -w "$PWD" -p "$PWD/Coffe/perf.json"
```

COFFE's installation instructions specify Linux, Docker, and Python 3.10+;
its image supplies `linux-perf`. The `coffe init` command is COFFE's own check
that its `cirron` collector can observe a positive instruction count.

### Validate the provisioned host

From that COFFE workspace (the directory containing `Coffe/`), run the gate in
this repository and save its output alongside the experiment evidence:

```bash
bash /path/to/promptOps/scripts/coffe-host-preflight.sh | tee coffe-host-preflight.txt
```

It refuses non-Linux machines, inaccessible Docker daemons, Python older than
3.10, a missing host `perf` tool, an unpinned or unbuilt COFFE checkout, and
hosts where either `perf stat -e instructions` or COFFE's own Docker/seccomp/
`cirron` path cannot count instructions. Do not begin collection until it
passes. Preserve the output with the run metadata and do not compare counts
across different hosts.

This only provisions and validates the measurement host. Preparing the
prediction file in COFFE's required format and running the paired experiment
remain separate steps; no runtime-efficiency claim is authorized before those
steps complete on this host.
