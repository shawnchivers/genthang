# Pure build selection: no generated-file writes or Gowin commands here.
set pad db9
if {[info exists ::env(GT_PAD)] && $::env(GT_PAD) ne ""} { set pad $::env(GT_PAD) }
if {[lsearch -exact {db9 raw uzetang} $pad] < 0} { error "GT_PAD must be db9, raw or uzetang" }

set pinout stock
if {[info exists ::env(GT_PINOUT)] && $::env(GT_PINOUT) ne ""} { set pinout $::env(GT_PINOUT) }
if {[lsearch -exact {stock breadboard breadboard-rev1} $pinout] < 0} {
    error "GT_PINOUT must be stock, breadboard or breadboard-rev1"
}
if {$pinout ne "stock"} {
    if {$pad ne "db9"} { error "GT_PINOUT=$pinout requires GT_PAD=db9" }
    puts stderr "warning: GT_PINOUT=$pinout is deprecated; using the canonical db9 pinout"
    set pinout stock
}
set video 720p
if {[info exists ::env(GT_VIDEO)] && $::env(GT_VIDEO) ne ""} { set video $::env(GT_VIDEO) }
# Output is always 720p60; the 1080i (selectable) and 800x480 builds were removed.
if {$video ne "720p"} { error "GT_VIDEO=$video was removed; Gen Thang outputs 720p only" }

# Colour mode and brightness menu: on for the raw handheld build, off for DB9 and UzeTang (no room left)
# Brightness (shares the scanline dimmer): on for raw, off for the others (no logic to spare)
set picture [expr {$pad eq "raw" ? 1 : 0}]
if {[info exists ::env(GT_PICTURE)] && $::env(GT_PICTURE) ne ""} { set picture $::env(GT_PICTURE) }
if {[lsearch -exact {0 1} $picture] < 0} { error "GT_PICTURE must be 0 or 1" }

foreach feature {GT_LADDER GT_NO_ADAPTIVE GT_NO_CORE_SWITCH} {
    set value 1
    if {[info exists ::env($feature)] && $::env($feature) ne ""} { set value $::env($feature) }
    if {[lsearch -exact {0 1} $value] < 0} { error "$feature must be 0 or 1" }
    set [string tolower $feature] $value
}

# GT_EXT_MCLK=1: Genesis master clock from the on-board MS5351 CLK0 (FPGA pin 10) at
# 53.766 MHz instead of 54 MHz from the 27 MHz crystal. The MS5351 must be set first
# from the BL616 console: pll_clk O0=53766K -s
set ext_mclk 0
if {[info exists ::env(GT_EXT_MCLK)] && $::env(GT_EXT_MCLK) ne ""} { set ext_mclk $::env(GT_EXT_MCLK) }
if {[lsearch -exact {0 1} $ext_mclk] < 0} { error "GT_EXT_MCLK must be 0 or 1" }

# GT_ANAGLYPH=1: red/cyan anaglyph 3D menu option in place of scanlines
set anaglyph 0
if {[info exists ::env(GT_ANAGLYPH)] && $::env(GT_ANAGLYPH) ne ""} { set anaglyph $::env(GT_ANAGLYPH) }
if {[lsearch -exact {0 1} $anaglyph] < 0} { error "GT_ANAGLYPH must be 0 or 1" }

set pad_cst "src/boards/nano20k_$pad.cst"
set output_base "genthang_nano20k_$pad"
set three_btn [expr {[info exists ::env(GT_3BTN)] && $::env(GT_3BTN) eq "1"}]
if {$three_btn} { append output_base "_3btn" }
if {$video ne "720p"} { append output_base "_$video" }
if {$ext_mclk} { append output_base "_extclk" }
if {$anaglyph} { append output_base "_3d" }
