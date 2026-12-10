# Pinned official NX30 Pro source fixtures

These four files are unmodified excerpts (whole source files) retrieved from
https://github.com/immortalwrt/immortalwrt at commit
`2e13223aaa378a2cfcd01b9739aef6fa3cc645e1` on 2026-12-08:

- target/linux/mediatek/image/filogic.mk
- target/linux/mediatek/filogic/base-files/etc/board.d/02_network
- target/linux/mediatek/dts/mt7981b-h3c-magic-nx30-pro.dts
- target/linux/mediatek/dts/mt7981b-h3c-magic-nx30-pro-nmbm.dts

Original licensing applies; DTS files carry their original SPDX notices.
They allow offline `git apply --check` and regression checks against actual
upstream files, not a maintained firmware source copy. They are insufficient
for compiling the DTS: the real kernel includes and dtc are still required.
Updating the source lock requires refreshing these fixtures from that exact
commit and revalidating the port, not adjusting fixtures to hide a bad patch.
