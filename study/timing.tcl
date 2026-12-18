# Comparative functional-mode timing only, with no parasitics or clock tree.
read_liberty $::env(APB_LIB)
read_verilog $::env(APB_NET)
link_design study_top
create_clock -name bus -period 10.0 [get_ports clk]
set_clock_transition 0.10 [get_clocks bus]
set_clock_uncertainty -setup 0.10 [get_clocks bus]
set_clock_uncertainty -hold 0.05 [get_clocks bus]
set_case_analysis 1 [get_ports reset_n]
set controls [get_ports {addr* sel wr enable wdata*}]
set data [get_ports rdata*]
set_input_transition 0.10 $controls
set_input_delay -clock bus -max 1.00 $controls
set_input_delay -clock bus -min 0.25 $controls
set_output_delay -clock bus -max 1.00 [all_outputs]
set_output_delay -clock bus -min -0.10 [all_outputs]
set_load 0.020 [all_outputs]
set starts [all_registers -clock_pins]
set ends [all_registers -data_pins]
puts "PORTS [llength $controls] [llength $data] [llength $starts] [llength $ends]"
report_units
check_setup -verbose -no_output_delay -multiple_clock -no_clock -loops -unconstrained_endpoints
foreach mode {max min} {
    foreach {label from to} [list pin_read $controls $data reg_read $starts $data \
        pin_store $controls $ends feedback $starts $ends] {
        puts "BEGIN $label $mode"
        report_checks -from $from -to $to -path_delay $mode -digits 5 -fields {fanout capacitance slew}
        puts "END $label $mode"
    }
    report_worst_slack -$mode -digits 5
}
foreach rule {max_capacitance max_slew} {
    puts "BEGIN $rule"
    report_check_types -$rule -violators -digits 5
    puts "END $rule"
}
puts APB_TIMING_COMPLETE
exit
