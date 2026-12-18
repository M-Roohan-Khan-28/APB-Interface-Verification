# APB RAM fanout and timing

At an illustrative **10 ns period**, both initial mappings missed the setup target at every tested corner. Driving smaller groups of loads through buffers gave positive setup and hold margins at all three corners in this pre-layout model. The trade-off is cell area.

| Design | Largest data or control fanout | Added buffers | Cell area (µm²) | Worst setup (ns) | Worst hold (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full reset | 257 | 0 | 84,233.2864 | −25.45231 | +0.25979 |
| Valid bits | 265 | 0 | 73,918.3936 | −23.34018 | +0.23956 |
| Full reset with buffers | 6 | 1,412 | 91,300.0640 | +4.66756 | +0.25979 |
| Valid bits with buffers | 6 | 1,415 | 81,000.1856 | +4.29008 | +0.23956 |

With the same fanout policy, valid-bit reset uses **11.28% less cell area** and gives up **0.37748 ns** of worst setup margin. Full reset clears the data itself. Use it when retention after reset is unacceptable. The [initial area comparison](README.md) used the unbuffered pair.

## Where delay accumulated

The [original typical-corner report](evidence/timing/original-tt_025C_1v80.log) shows an address decode cell driving 257 loads on the read path. Its modeled delay alone was 13.26459 ns. Large loads and transition violations put these raw estimates outside normal operating conditions. Use them to identify overloaded nets. Extrapolated slack is a poor predictor of actual silicon performance.

[The rewrite](fanout.py) works on copies of the two pinned Yosys netlists. It inserts trees of SKY130 HD `buf_2` cells, limiting each data and control branch to six input pins. Clock and reset remain untouched. At the slow corner the worst path after buffering starts at an address input and ends at a read-data output on both designs. No capacitance or slew violations were reported on either buffered design at these corners.

| SKY130 HD model | Full reset setup / hold (ns) | Valid bits setup / hold (ns) |
| --- | ---: | ---: |
| Typical, 25 °C, 1.80 V | [+6.27205 / +0.43000](evidence/timing/original-tree-tt_025C_1v80.log) | [+5.94136 / +0.39968](evidence/timing/valid-tree-tt_025C_1v80.log) |
| Slow, 100 °C, 1.60 V | [+4.66756 / +0.78156](evidence/timing/original-tree-ss_100C_1v60.log) | [+4.29008 / +0.81466](evidence/timing/valid-tree-ss_100C_1v60.log) |
| Fast, −40 °C, 1.95 V | [+6.89304 / +0.25979](evidence/timing/original-tree-ff_n40C_1v95.log) | [+6.67568 / +0.23956](evidence/timing/valid-tree-ff_n40C_1v95.log) |

## Conditions and validation

[OpenSTA constraints](timing.tcl) model an ideal bus clock with 0.10 ns setup and 0.05 ns hold uncertainty. Input and clock transitions are 0.10 ns. Input delays are 0.25 to 1.00 ns. Output delays are −0.10 to 1.00 ns with 20 fF per output. The four path groups are input to read data, register to read data, input to register and register feedback. The script reconciles their worst slack against the global result for both max and min paths.

These are study assumptions. The comparison holds reset inactive and excludes recovery, removal, clock-tree effects, routing parasitics, physical placement, power, timing signoff and hardware validation. It establishes no system frequency guarantee.

Removing the new buffer stages in memory must restore the original graph exactly. A deliberate miswire triggered the expected rejection in each design. [Unit tests](test_fanout.py) also check boundary sizes, loops and a changed reset pin. Yosys checked both rewritten netlists. Zero-delay Liberty-derived replay passed **1,926 pin checks** on each ([full reset](evidence/timing/original-tree-pulse.log), [valid bits](evidence/timing/valid-tree-pulse.log)). This replay checks function separately from timing.

## Reproduce

Use the [mapping environment](README.md#reproduce-from-the-repository-root) plus OpenSTA 2.7.0. Run from the repository root on Linux with fresh output paths.

```sh
set -e
python3 -B study/test_fanout.py -v
python3 -B study/map.py ../apb-map-new
python3 -B study/timing.py ../apb-map-new ../apb-timing-new
```

The [measurement record](evidence/timing/timing.json) includes input and output hashes, command exits, tools, corner results and electrical violation counts. The two input netlists must match the earlier mapping byte for byte. Exit 0 and `MEASURED` indicate that the comparison completed. Use each corner's `within_limits` field for the modeled outcome. The unbuffered failures remain visible. The [published logs](evidence/timing) preserve all reported worst paths and show up to five violating rows per electrical rule, with total counts. Local reproduction writes the complete logs.
