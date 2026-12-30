# Headless Verilator testbenches for Gen Thang on the Nano 20K.
#   make ref   - golden model: Genesis core + original BRAM VRAM + ideal memory
#   make dut   - md20k_core (iosys menu softcore + firmware, SDRAM controller w/ VRAM)
#                against strict SDRAM, SPI flash and TF card models
#   make run-ref ARGS="-n 300 -d 100,200"   /   make run-dut ARGS=...
#   make textdisp - render the menu overlay alone to run/textdisp/overlay_*.ppm
# Pass your own ROM with ROM=/path/to/game.md (no ROM is shipped). The DUT boots the
# menu firmware (../firmware/firmware.bin) and loads the ROM from sd.img (FAT32).
# MTOOLS is a directory prefix for mcopy/mdir when they are not on PATH (trailing /).
ROM ?=
FIRMWARE ?= ../firmware/firmware.bin
MTOOLS ?=
D = ../src
VERILATOR ?= verilator
REF_MDIR ?= obj_ref
DUT_MDIR ?= obj_dut
CDEFS ?=

CORE = $D/system.sv $D/gpio_buttons.v \
	$D/fx68k/verilator/fx68k.sv $D/fx68k/verilator/fx68kAlu.sv $D/fx68k/verilator/uaddrPla.sv \
	$D/vdp/vdp.v $D/common/dpram_block.v $D/common/sdpram_block.v $D/common/dpram.v $D/common/dpram32_block.v \
	$D/peripherals/gen_io.sv \
	$D/jt89/jt89_mixer.v $D/jt89/jt89_noise.v $D/jt89/jt89_tone.v $D/jt89/jt89_vol.v $D/jt89/jt89.v \
	$(wildcard $D/jt12/*.v $D/jt12/adpcm/*.v $D/jt12/mixer/*.v) \
	$D/peripherals/genesis_lpf.v $D/peripherals/audio_iir_filter.v \
	$D/t80/t80_alu.v $D/t80/t80.v $D/t80/t80_mcode.v $D/t80/t80_reg.v $D/t80/t80s.v

REF_SRCS = tb_ref.sv ideal_mem.sv perf68k.sv $D/vdp/vram.v $(CORE)
IOSYS = $D/memory/sdram_md20k.v $D/iosys/iosys_picorv32.v $D/iosys/picorv32.v $D/iosys/textdisp.v \
	$D/iosys/simpleuart.v $D/iosys/simplespimaster.v $D/iosys/spiflash.v $D/iosys/spi_master.v
DUT_SRCS = tb_dut.sv perf68k.sv $D/frame_sync.sv sdram_model.sv spiflash_model.sv sd_card_model.sv $D/md20k_core.sv \
	$(IOSYS) $(CORE)

VFLAGS = --cc --exe --build -j 4 -O3 --x-assign fast --x-initial fast --noassert \
	+1800-2017ext+sv -Wno-fatal -Wno-PINMISSING -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-lint -Wno-style \
	-Wno-MULTIDRIVEN -Wno-UNOPTFLAT -Wno-CASEINCOMPLETE -Wno-TIMESCALEMOD \
	-I$D -I$D/fx68k -I$D/vdp -CFLAGS "-O2"
# the board DUT keeps the iosys UART so the firmware's debug log reaches the console
DUT_VFLAGS = +define+SERIAL_UPLOAD

.PHONY: ref dut run-ref run-dut hex clean textdisp genesis-pad snes-pads uzetang gen-io picture-modes anaglyph picture-settings display-modes jt12-reset test-roms vdp-timing

hex: rom8.hex fw8.hex sd.img
rom8.hex: mkhex.py
	@test -n "$(ROM)" || { echo "set ROM=/path/to/game.md"; exit 1; }
	python3 mkhex.py "$(ROM)"

# firmware as the SPI flash sees it at 0x500000 (256KB, erased bytes 0xFF)
fw8.hex: $(FIRMWARE)
	python3 -c "import sys; d=open(sys.argv[1],'rb').read(); d+=b'\xff'*(262144-len(d)); \
		open('fw8.hex','w').write('\n'.join('%02x'%b for b in d)+'\n')" $(FIRMWARE)

# 64MB FAT32 TF card image holding the ROM
sd.img:
	@test -n "$(ROM)" || { echo "set ROM=/path/to/game.md"; exit 1; }
	rm -f $@ && mkfs.vfat -C -F 32 -s 1 $@ 65536 > /dev/null
	MTOOLS_SKIP_CHECK=1 $(MTOOLS)mcopy -i $@ "$(ROM)" ::/
	MTOOLS_SKIP_CHECK=1 $(MTOOLS)mdir -i $@ ::/

ref: hex
	$(VERILATOR) $(VFLAGS) --top-module tb_ref --Mdir $(REF_MDIR) \
		-CFLAGS '-DTOP_HEADER=\"Vtb_ref.h\" -DTOP_CLASS=Vtb_ref $(CDEFS)' $(REF_SRCS) tb_main.cpp -o tb_ref

dut: hex
	$(VERILATOR) $(VFLAGS) $(DUT_VFLAGS) --top-module tb_dut --Mdir $(DUT_MDIR) \
		-CFLAGS '-DTOP_HEADER=\"Vtb_dut.h\" -DTOP_CLASS=Vtb_dut -DIS_DUT $(CDEFS)' $(DUT_SRCS) tb_main.cpp -o tb_dut

run/%:
	mkdir -p $@ && cd $@ && ln -sf ../../../src/fx68k/microrom.mem ../../../src/fx68k/nanorom.mem \
		../../../src/iosys/demofont.hex ../../rom8.hex ../../rom16.hex ../../rom32.hex ../../fw8.hex \
		../../sd.img .

textdisp: run/textdisp
	$(VERILATOR) --cc --exe --build -j 4 -O3 -Wno-fatal -Wno-lint -Wno-style --top-module textdisp \
		--Mdir obj_textdisp $D/iosys/textdisp.v tb_textdisp.cpp -o tb_textdisp
	cd run/textdisp && ../../obj_textdisp/tb_textdisp 16 .

genesis-pad:
	$(VERILATOR) --cc --exe --build -j 4 -O3 -Wno-fatal -Wno-lint -Wno-style --top-module genesis_pad \
		--Mdir obj_genesis_pad $D/iosys/genesis_pad.v tb_genesis_pad.cpp -o tb_genesis_pad
	./obj_genesis_pad/tb_genesis_pad

snes-pads:
	$(VERILATOR) --cc --exe --build -j 4 -O3 -Wno-fatal -Wno-lint -Wno-style --top-module snes_pads \
		--Mdir obj_snes_pads $D/iosys/snes_pads.v tb_snes_pads.cpp -o tb_snes_pads
	./obj_snes_pads/tb_snes_pads

# Whole UzeTang Board build (mdtang_top, GT_PAD_UZETANG): SNES pads, both SD slots, USER button
uzetang: hex run/uzetang
	mkdir -p obj_uzetang/inc && printf '`define GT_PAD_UZETANG\n`define GT_LADDER\n`define GT_NO_ADAPTIVE\n`define GT_NO_CORE_SWITCH\n' > obj_uzetang/inc/pad_config.vh
	$(VERILATOR) $(subst -I$D ,-Iobj_uzetang/inc -I$D ,$(VFLAGS)) -Wno-BLKANDNBLK --top-module tb_uzetang --Mdir obj_uzetang \
		tb_uzetang.sv sdram_model.sv spiflash_model.sv sd_card_model.sv $D/mdtang_top.sv $D/md20k_core.sv \
		$D/nano20k/gowin_pll_sys.v $D/nano20k/gowin_pll_hdmi.v $D/iosys/snes_pads.v $D/audio_dac.v \
		$D/framebuffer_sync.sv $D/frame_sync.sv $(wildcard $D/hdmi/*.sv) $(IOSYS) $(CORE) tb_uzetang.cpp -o tb_uzetang
	cd run/uzetang && ../../obj_uzetang/tb_uzetang sd.img board && ../../obj_uzetang/tb_uzetang sd.img micro

gen-io:
	$(VERILATOR) --cc --exe --build -j 4 -O3 -Wno-fatal -Wno-lint -Wno-style --top-module gen_io_minimal \
		-GAUTO_PAD_TYPE=1 --Mdir obj_gen_io $D/peripherals/gen_io.sv tb_gen_io.cpp -o tb_gen_io
	./obj_gen_io/tb_gen_io

picture-modes:
	$(VERILATOR) --binary --timing -j 4 -Wno-fatal -Wno-TIMESCALEMOD \
		--top-module picture_modes_tb --Mdir obj_picture_modes \
		../tests/picture_modes_tb.sv $D/framebuffer_sync.sv $D/frame_sync.sv
	./obj_picture_modes/Vpicture_modes_tb

anaglyph:
	$(VERILATOR) --binary --timing -j 4 -Wno-fatal -Wno-TIMESCALEMOD \
		--top-module anaglyph_tb --Mdir obj_anaglyph \
		../tests/anaglyph_tb.sv $D/framebuffer_sync.sv $D/frame_sync.sv
	./obj_anaglyph/Vanaglyph_tb

picture-settings:
	mkdir -p obj_picture_settings
	$(CC) -std=c11 -O2 -ffunction-sections -fdata-sections -Wl,--gc-sections \
		-Wno-int-to-pointer-cast ../tests/test_picture_settings.c -o obj_picture_settings/test_picture_settings
	./obj_picture_settings/test_picture_settings

display-modes:
	$(VERILATOR) --binary --timing -j 4 -Wno-fatal -Wno-TIMESCALEMOD -Wno-BLKANDNBLK \
		--top-module display_modes_tb --Mdir obj_display_modes \
		../tests/display_modes_tb.sv $D/framebuffer_sync.sv $D/frame_sync.sv $D/hdmi/*.sv
	./obj_display_modes/Vdisplay_modes_tb

jt12-reset:
	$(VERILATOR) --binary --timing -j 4 -Wno-fatal -Wno-lint -Wno-style -Wno-TIMESCALEMOD -O3 \
		--top-module jt12_reset_tb --Mdir obj_jt12_reset -I$D/jt12 ../tests/jt12_reset_tb.sv \
		$(wildcard $D/jt12/*.v $D/jt12/adpcm/*.v $D/jt12/mixer/*.v)
	./obj_jt12_reset/Vjt12_reset_tb

# ROM-free test programs (tests/roms/*.s); needs m68k binutils (M68K = tool prefix)
M68K ?= m68k-linux-gnu-
test-roms: $(patsubst ../tests/roms/%.s,roms/%.bin,$(wildcard ../tests/roms/*.s))
roms/%.bin: ../tests/roms/%.s
	mkdir -p roms
	$(M68K)as -m68000 --register-prefix-optional $< -o roms/$*.o
	$(M68K)ld -Ttext=0 -e start --oformat=binary roms/$*.o -o $@

# VDP counter and DMA timing against documented NTSC H40 values (tests/roms/vdp_timing.s).
# Builds the reference testbench for the test program, so it replaces rom*.hex here.
vdp-timing: roms/vdp_timing.bin
	python3 mkhex.py roms/vdp_timing.bin
	$(VERILATOR) $(VFLAGS) --top-module tb_ref --Mdir $(REF_MDIR) \
		-CFLAGS '-DTOP_HEADER=\"Vtb_ref.h\" -DTOP_CLASS=Vtb_ref $(CDEFS)' $(REF_SRCS) tb_main.cpp -o tb_ref
	$(MAKE) run/ref
	cd run/ref && ../../$(REF_MDIR)/tb_ref -n 20 | python3 ../../../tests/check_vdp_timing.py

run-ref: ref run/ref
	cd run/ref && ../../$(REF_MDIR)/tb_ref $(ARGS)

run-dut: dut run/dut
	cd run/dut && ../../$(DUT_MDIR)/tb_dut $(ARGS)

clean:
	rm -rf obj_ref obj_dut obj_ref_* obj_dut_* obj_refdbg obj_dutdbg obj_ymclk obj_textdisp obj_genesis_pad obj_snes_pads obj_uzetang obj_gen_io run rom8.hex rom16.hex rom32.hex \
		obj_picture_modes obj_picture_settings fw8.hex sd.img
	rm -rf obj_display_modes obj_jt12_reset roms
