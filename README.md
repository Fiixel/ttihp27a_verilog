![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg) ![](../../workflows/fpga/badge.svg)

# TinyPIO v0.4.1 for Tiny Tapeout

Read and write registers and eight program slots using [SPI mode 0](docs/info.md#spi-programming). See the [Arduino example](examples/TinyPIO/TinyPIO.ino) for a square wave on GPIO0.

Version 0.4.1 preserves the V0.4 pins, instruction set and SPI interface.
The VERSION register still reads 0x04.

## RTL organization

| File | Responsibility |
| --- | --- |
| [project.v](src/project.v) | Tiny Tapeout ports, input synchronizers and module connections |
| [tinypio_spi.v](src/tinypio_spi.v) | Mode 0 shift registers, frame length and MISO timing |
| [tinypio_regs.v](src/tinypio_regs.v) | Address decoding, program memory, control and status |
| [tinypio_core.v](src/tinypio_core.v) | Execution, clock divider, GPIO, IRQ and data registers |
| [tinypio_defs.vh](src/tinypio_defs.vh) | Shared opcode and register constants |

All modules use the system clock. SPI provides a one-cycle finish signal
on synchronized CS deassertion. The register block checks the frame length
and decodes writes on that edge. The core sees the old instruction and
operands during a simultaneous write, as in V0.4.

## What is Tiny Tapeout?

Tiny Tapeout is an educational project that aims to make it easier and cheaper than ever to get your digital and analog designs manufactured on a real chip.

To learn more and get started, visit https://tinytapeout.com.

## Development

See [the instruction set and loading example](docs/info.md) and [simulation instructions](test/README.md).

The GitHub action will automatically build the ASIC files using [LibreLane](https://www.zerotoasiccourse.com/terminology/librelane/).

## Enable GitHub actions to build the results page

- [Enabling GitHub Pages](https://tinytapeout.com/faq/#my-github-action-is-failing-on-the-pages-part)

## Resources

- [FAQ](https://tinytapeout.com/faq/)
- [Digital design lessons](https://tinytapeout.com/digital_design/)
- [Learn how semiconductors work](https://tinytapeout.com/siliwiz/)
- [Join the community](https://tinytapeout.com/discord)
- [Build your design locally](https://www.tinytapeout.com/guides/local-hardening/)

## What next?

- [Submit your design to the next shuttle](https://app.tinytapeout.com/).
- Edit [this README](README.md) and explain your design, how it works, and how to test it.
- Share your project on your social network of choice:
  - LinkedIn [#tinytapeout](https://www.linkedin.com/search/results/content/?keywords=%23tinytapeout) [@TinyTapeout](https://www.linkedin.com/company/100708654/)
  - Mastodon [#tinytapeout](https://chaos.social/tags/tinytapeout) [@matthewvenn](https://chaos.social/@matthewvenn)
  - X (formerly Twitter) [#tinytapeout](https://twitter.com/hashtag/tinytapeout) [@tinytapeout](https://twitter.com/tinytapeout)
  - Bluesky [@tinytapeout.com](https://bsky.app/profile/tinytapeout.com)
