# How much does clearing the APB RAM cost?

**[Timing follow-up](TIMING.md)** · Both unbuffered designs below missed a 10 ns study target. After limiting fanout, both met the modeled constraints at three corners. The buffered valid-bit design used 11.28% less cell area than the buffered full-reset design.

The [released RAM](../rtl/design.sv) clears 2,048 data bits on asynchronous reset. The [experimental RAM](valid_ram.sv) clears 64 valid bits and masks invalid reads to zero. On the same SKY130 HD mapping, estimated cell area fell **12.25%**. This trades physical erasure for a smaller implementation. Keep the released design when reset must clear the payload itself.

| Measured at the same top-level pins | Released | Valid bits |
| --- | ---: | ---: |
| Asynchronously reset flip-flops | 2,048 | 64 |
| Enabled data flip-flops | 0 | 2,048 |
| Explicit two-input mux cells | 2,048 | 0 |
| Total mapped cells | 5,390 | 3,485 |
| Sequential area (µm²) | 51,249.1520 | 63,100.5184 |
| Total cell area (µm²) | 84,233.2864 | 73,918.3936 |

The sequential cells cost more in the alternative. The main saving comes from replacing the baseline's individual feedback muxes with enabled flip-flops. The [cell breakdown](evidence/mapped/results.json) and [original](evidence/mapped/original-map.log) and [experimental](evidence/mapped/valid-map.log) mapping logs record the specific library choices. Other libraries and inferred memory macros can change this result.

## What was tested

Baseline commit `73d4afcd0ba777543e84ba4b62a411de5e85bc1e`. Both designs use the existing interface. A selected ACCESS write commits on a rising edge. A selected read is combinational in SETUP and ACCESS. The low two address bits alias, PREADY stays high and PSLVERR stays low. Invalidated words stay masked until rewritten.

| Test | Released | Valid bits |
| --- | ---: | ---: |
| Portable checks | 1,317 | 1,317 |
| Contract checks, seed `0x28AB6407` | 2,697 | 2,697 |
| Contract transfers | 153 writes, 520 reads | 153 writes, 520 reads |
| [Between-clock reset](pulse_test.sv), RTL | 1,926 checks | 1,926 checks |
| Same test, mapped logic at zero delay | 1,926 checks | 1,926 checks |

The RTL run also qualified the standalone monitor once with three negative cases and one legal back-to-back case. The existing benches use their original oracles. For the alternate binding the runner changes just the module name in temporary bench copies. [RTL commands, results and input hashes](evidence/rtl/results.json) include each compiled source hash.

The pulse test fills all 64 words, reads alias addresses and asserts reset during a selected read entirely between rising edges. It checks zero immediately after assertion, reads all 256 byte addresses after release, writes one word and checks every address again. Each completed transfer has three pin samples. The test also checks three points outside those transfers.

The [disposable control](evidence/rtl/control/fault/pulse_test.log) removes asynchronous sensitivity from the valid-bit reset. At 2,583 ns, address `FD` returned `A561007F` instead of zero. ModelSim returned 0 despite the fatal. The [child wrapper](evidence/rtl/control/results.json) exited 1 and the parent required the exact diagnostic. Both the parent and mapping scripts exited 0.

## Reproduce from the repository root

Use new output paths outside the checkout. On Windows with ModelSim Intel FPGA Starter Edition 2020.1 and vlib, vlog and vsim on PATH, run

```powershell
python -B study/verify.py ..\apb-rtl-new
if ($LASTEXITCODE -ne 0) { throw 'RTL comparison failed' }
```

For mapping, use Linux with Yosys 0.62, its slang plugin, ABC and Icarus Verilog 13.0 (development build). Set SKY130A to the installed sky130A PDK root. The exact HD TT 25 °C, 1.80 V Liberty hash and tool versions are in the [mapping record](evidence/mapped/results.json).

```sh
python3 -B study/map.py ../apb-mapped-new
```

The script maps the common [pin wrapper](top.sv), checks cell connections and builds zero-delay simulation models from Liberty. The initial setup missed the library pin directions for the structural check and stopped there. The reported run explicitly loads the library before checking both netlists. Logs omit empty streams and the verbose Icarus version banner. Published text uses LF, trims trailing whitespace and substitutes `$SKY130A` for the local PDK root.

This is a bounded register-based comparison. The pulse replay does not prove equivalence for every possible sequence. Routing, reset-tree cost, timing, power, physical signoff, hardware and full APB compliance are outside this study. The original advanced verification environment, constrained randomization and functional coverage were **NOT RUN** here.
