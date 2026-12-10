# Live download and delivery verification

**December 10, 2026 · Samery 0.2.0**

Each request started with a fresh Apple Music link in a private Samery bot chat. Samery downloaded the source audio, validated each FLAC, and uploaded it to Telegram. Delivery receipts matched the file size on disk for all ten files. For the album and playlist, the sequence of messages matched the order returned by Apple Music.

| Test | Source | Confirmed deliveries | FLAC quality |
| --- | --- | ---: | --- |
| Single song | [The Beach](https://music.apple.com/us/song/1487862607) by Alexandre Desplat | 1 / 1 | 24-bit / 48 kHz |
| Full album | [Eden (Original Motion Picture Soundtrack)](https://music.apple.com/us/album/eden-original-motion-picture-soundtrack/1867475132) by Diego Guarnieri | 7 / 7 | 24-bit / 48 kHz |
| Full playlist | [Untitled Playlist](https://music.apple.com/us/playlist/untitled-playlist/pl.31bae20bacde4795a483827e31e1138d) by Cg3rd | 2 / 2 | 16-bit / 44.1 kHz |

## Confirmed order

**Eden**

1. Veiled
2. Insemination
3. Head in a Pot
4. Morbid
5. Growth
6. Pruning
7. Unveiled

**Untitled Playlist**

1. Bigger
2. Heaven Sent

Apple Music returned two tracks for this playlist at the time of the test. Playlist membership and order can change.

## Reproduce the local checks

Use the [setup guide](SETUP.md) to install the public downloader and configure your own session. Run `samery-flac download` for each link, then `samery-flac status` to check the saved track count and checksums. The Telegram results above are observations from the live Samery integration. GitHub Actions uses generated audio for its offline checks.
