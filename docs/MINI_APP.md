# Samery Music Mini App

Samery Music is the Telegram player for the Samery channel's FLAC collection.
Open the Mini App from the bot's **Open Samery** button to browse and listen.
The public collection is available without a Premium pass.

This guide covers the Telegram experience. For the standalone FLAC CLI, see
the [repository README](../README.md).

## Quick start

| I want to… | Where to go |
| --- | --- |
| Find something already published | Use the search field on **Collection** |
| Start a full release | Open **Albums**, expand a release, and tap **Play Album** |
| Save a published file | Tap **Download in Telegram** on its track card |
| Request a new download | Open **Premium**, then use the separate **Search** and **Downloads** tabs with an active pass |
| Check a running download | Tap **Download Status** in the bot chat or send `/downloadstatus` |

### Check an album that arrives in separate messages

Use **Download Status** in the bot chat to check active work. A track already
visible and playable in Telegram can be available while another track in the
same album is still pending. If a delivery is reported as unconfirmed, check
the chat before requesting a second copy.

## Find a release

Use **Take Music** for individual tracks and **Albums** to browse tracks grouped by release.
The Collection search matches song titles, album titles, and artist names.
Inside a section, use the artist, bit depth, and sample rate filters to narrow
the results. For example, start with an artist name on **Collection**, open a
matching release, and expand its track list. To compare quality across
releases, open **Albums**, select an artist, and then choose a sample rate.
Use **Show more** when the current results page ends.

**Recently added** lists new items in the collection. Tap the heart to save a
track or album in **Favorites**. **Continue listening** takes you back to the
last saved playback position. In the signed-in Mini App, favorites and
playback position can sync across devices.

## Listen or open the original post

Tap **Play** to listen in the Mini App. A track card shows its available
artwork and audio details, including bit depth and sample rate when known.
The player streams the FLAC associated with the channel post.

Use **Download in Telegram** to jump to that post and save the file there.
For a release with a channel link, **Open in Telegram** takes you to the
associated post.

An audio label such as `24-bit · 96 kHz` describes the listed audio file's bit
depth and sample rate. Look for those values on the track card before choosing
a release. If playback cannot start in the Mini App, use the play control once
more or open the linked Telegram post.

## Play an album and queue tracks

**Play Album** starts playback in disc and track order. The player stays on
screen while you browse. Use **Play next** to choose a track to hear next,
then open **Queue** to move queued tracks up or down or remove them.

Playback returns to the album after the queue finishes. A later album track
that you have already played through the queue is skipped when the album
reaches it.

For example, start a three-track album from Track A. While A plays, choose
**Play next** on Track C. The order becomes **A → C → B**. With several tracks
queued, open **Queue** to see their current order. Move a track up one position
with **↑**, move it down with **↓**, or remove it with **×**.

## Discover tracks with Radio and Versions

On a track card, tap **Start radio** to begin with that track and queue a
session of up to 25 tracks from the Samery collection. Open **Queue** to see
the radio order, or tap a track in that list to jump to it. Tracks queued
manually with **Play next** take priority before the radio resumes.

When Samery has multiple catalog entries for a song, **Versions** lets you
compare releases side by side. Check the release title, bit depth, sample rate,
and file size where available. Play the version you want or open its Telegram
post from the same card.

## Preview mood collections

Find **Moods** below **Soundtracks** on the Collection page. Its four illustrated
sets are **Energy** for higher-tempo listening, **Focus** for instrumental work
sessions, **Night** for late listening, and **Solitude** for quieter tracks.

During the preview, a dark **Coming soon.** overlay keeps the covers visible
while the tiles are disabled for taps, clicks, and keyboard activation. When
Moods opens, select a set to see its track list and use **Play all** to play
it in order. The sets use FLAC tracks already available in the public collection.

## Read synced lyrics

Open **Lyrics** in the player. When the file contains timed lyrics, the
active line follows playback. Tap any timed line to jump to its position.
Word-level highlighting follows embedded word timestamps where available
and estimates word timing on tracks that provide only line timestamps.

If the lyrics are ahead of or behind the vocals, open **Adjust timing**.
**Earlier** and **Later** move the lyrics in 0.1-second steps, and **Reset**
restores the original timing. Samery saves each adjustment for that track and
syncs new adjustments in the signed-in Mini App.

To tune a late line, listen to the start of the vocal phrase and tap **Earlier**
twice for a 0.2-second shift. Tap the lyric line to replay from its adjusted
position and check the result. Use **Later** if it moves ahead of the vocals.
The adjustment can move the text up to five seconds in either direction.

## Save a moment in a track

Tap **Bookmark** in the player while a track is open to save the current
playback position. Go to **Collection → Bookmarks** and use **Play from** beside
the saved timestamp to return to that moment. You can remove a timestamp
from the same list. Bookmarks saved while signed in are available on your
other devices.

## Open a curated playlist

Open **Playlists** under Collection, select a playlist, and tap **Play playlist**
to hear its tracks in the published order. **Copy link** gives you a shareable
Telegram link.

The owner can create, edit, reorder, and publish playlists using tracks from
the public collection. A direct link opens the selected playlist when the
bot's Main Mini App is configured. Otherwise the link opens the bot chat,
where **Open playlist** takes you to the selection.

A shared link opens the published playlist for the recipient to start with
**Play playlist**. Edits to the published track order appear under the same
link. If the owner unpublishes a playlist, its shared link stops opening it.

## Build a playlist with someone

Go to **Playlists → My playlists** and open a playlist you own. Tap
**Invite a collaborator** to copy an invitation. The recipient opens the link
in Telegram and taps **Join playlist**. The playlist appears under **My playlists**.

A collaborator can find and add tracks from the public collection. The
owner controls the name and order and can use **Stop collaboration** to revoke
the invitation and remove collaborator access. Use **Copy link** for a
listening link when ordinary link sharing is enabled.

## Follow artists

Open **Following** in the signed-in Mini App, search for an artist, and select
**Follow**. The bot can then send a message when new tracks by that artist
appear in the collection. Allow Samery to message you if Telegram prompts
for permission.

Use **Unfollow** in the Mini App or send `/following` to the bot to manage your
follows. A new follow starts with future additions. An artist notification
includes channel links and an **Unfollow artist** button. Use that button
when you want to stop alerts for that artist from the chat.

## Suggest music

Tap **Suggest music** or send `/suggest` in the bot chat. You can send a track
or album name, a link, a clip, or an audio attachment. Suggestions go to the
owner's private inbox.

For a text suggestion, write the song or album title with the artist name.
You can also send it in one message, such as `/suggest Track title — Artist
name`. The bot confirms that it saved the suggestion and shows its number.
The owner can answer privately in the bot or send the public channel link
when the suggestion is added.

Open **Collection → My suggestions** in the signed-in Mini App to check
your submissions. **Awaiting review** means Samery has saved the request.
**Waiting for release** means the owner has set it to be followed until it
appears. **Replied in Telegram** means the owner sent a reply in the bot chat.
When an entry says **Added to Samery**, use **Open in Telegram** to jump to
the published release.

## Request a new download

The public player and channel links are available from **Collection**.
**Premium** covers new download requests from Apple Music, YouTube, and
SoundCloud through the bot. Purchase the annual pass with Telegram Stars.
The annual pass is a one-time purchase. After Telegram confirms the payment,
return to **Search** to choose a source or paste a supported link. Check
**Downloads** for request progress and your private bot chat for delivery.

## Receive a Samery Premium gift

A gift activates a 360-day Samery Premium pass. The recipient does not
have to pay or accept an invoice. Open **Premium** in the Mini App to
check your access and use the download features.

The owner sends a gift from the private bot chat with
**More → 💎 Gift Premium** by entering the recipient’s numeric Telegram ID.
Samery confirms delivery status to the owner and sends the recipient a
private gift message. If the recipient has not started the bot yet, open
the Samery bot chat and tap **Start** to receive the pending notification.

## Check progress and resume an album

Send `/downloadstatus` in the Samery bot chat for a status card at the bottom
of the conversation. You can also tap **Download Status** when it appears beside **More** on the
chat keyboard. Where the private menu is available, `/menu` refreshes its buttons.

The card shows the queue and, for an active Apple Music download, the current
step. During an album, look for the track's position, such as **6/14**, along
with the stage and time spent in that step. Tap **Refresh** to update the same
card. When the queue is empty, the card can show the latest recorded result
or a saved album's status.

Album cards show the saved track list and delivery progress. If Telegram
didn't confirm a track, use `/uploads` and check the bot chat for that file.
Choose **Already received** when you can see it, or **Not received — retry**
when it is missing. Then choose **Continue unfinished** for the album.
The bot skips tracks with confirmed delivery.

## Add a finished album to a collection

In the owner's private bot chat, wait for the full album download to finish.
Tap **Add All Album Tracks to Collection**, then choose the mood, film, or TV
series. Samery prepares any required channel posts before opening the
collection chooser. Every selected track needs a confirmed channel post.

If the album has already been published through **Add Album to Mini App**, its
confirmation card also offers the bulk collection button. New entries follow
the album order. If a track is already in the destination, Samery keeps that
entry and reports how many tracks were added.
