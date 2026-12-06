# Separate reusable APB UVM adapter

The reusable environment lives in
[AMBA-Protocol-Verification at source 8b9e32171408eaa71fc8e5008128c8b0a8ee6709](https://github.com/M-Roohan-Khan-28/AMBA-Protocol-Verification/blob/8b9e32171408eaa71fc8e5008128c8b0a8ee6709/docs/ADVANCED_APB.md).
Adapter 0 pins this repository's unchanged RTL to
`e30fd5242a1e84be92107d6be75652220748a8a7` and respects its 64-word,
low-address-bit alias, always-ready/no-error contract.

The new environment has a passive public-pin monitor, independent memory
scoreboard, deterministic sequences and concurrent assertions. A separate
coverage mode contains requirements-based covergroups; its execution and
export require the verification-feature licence. Procedural requirement hit
counts are not simulator functional coverage.

The original class/coverage environment in this repository remains intact and
**NOT RUN** while `svverification` is unavailable. Running the new deterministic
UVM environment does not establish that original environment's result or
equivalent coverage, full APB compliance, synthesis, timing or hardware behavior.

After checking out the immutable AMBA source linked above, run from its root
with Python, Git, Questa 2025.2 and its matching UVM 1.2 library:

```powershell
python scripts/run_apb_uvm.py --sim-bin C:\MXR\Quartus\25.1\questa_fse\win64 --uvm-lib C:\MXR\Quartus\25.1\questa_fse\uvm-1.2 --uvm-include C:\MXR\Quartus\25.1\questa_fse\verilog_src\uvm-1.2\src --adapters 0 --output C:\short\apb64-uvm-new
if ($LASTEXITCODE -ne 0) { throw 'APB UVM or assertion qualification failed or was blocked' }
```

Use a fresh output directory and run only one Questa session at a time on the
tested node-locked Starter licence. The runner fetches this source at its full
SHA and verifies a clean detached checkout. These documentation additions do
not change RTL, testbenches, licence, attribution or historical evidence.

## Accepted merged-source evidence

The complete accepted shared run is **9/9**, actual wrapper exit **0**, at AMBA `8b9e32171408eaa71fc8e5008128c8b0a8ee6709`. [Its tested combined reproduction](https://github.com/M-Roohan-Khan-28/AMBA-Protocol-Verification/blob/d826c798bc7c1d07204a2db414128f6f0774d0fe/reports/advanced-apb-merged-2026-11-08/SUMMARY.md#tested-reproduction-command) runs both real adapters, the synthetic responder and six shared assertion controls. The selected-adapter command above is a narrower diagnostic, not the complete nine-substep release. Shared results are counted once across the two APB repositories.

A clean detached GitHub clone passed 1,280 accepted transfers and 2,048 independent comparisons for this adapter,
plus the shared five expected-negative assertion detections and one legal
assertion control. The combined three-adapter/nine-substep wrapper exited 0.
See the [immutable raw evidence and summary](https://github.com/M-Roohan-Khan-28/AMBA-Protocol-Verification/blob/d826c798bc7c1d07204a2db414128f6f0774d0fe/reports/advanced-apb-merged-2026-11-08/SUMMARY.md).
The earlier [separate capability/fault report](https://github.com/M-Roohan-Khan-28/AMBA-Protocol-Verification/blob/2a337d28e718f274d44b0eb7cad80efd745a1331/reports/advanced-apb-2026-11-08/SUMMARY.md) retains a deliberate read-data fault with an independent scoreboard fatal and wrapper exit 1; that fault campaign was not rerun by the merged-source closeout. Functional coverage export remains NOT RUN; no percentage is claimed.
