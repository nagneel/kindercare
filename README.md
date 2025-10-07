# kindercare_sync

A script to download pictures and videos from the Kindercare website.

## Description

This script, `kcsync`, is a utility for downloading media from your child's Kindercare classroom page. It uses a local database (`id.db`) to keep track of downloaded files, so you can run it multiple times without re-downloading media.

## Dependencies

The following command-line tools are required:

*   `curl`
*   `jq`
*   `exiftool`
*   `ffmpeg`

For optional image captioning, you will also need:

*   `ImageMagick`

## Setup

### Child ID

You must provide your child's ID to the script. To find this ID:

1.  Log in to [classroom.kindercare.com](https://classroom.kindercare.com).
2.  Navigate to the "Manage Children" page.
3.  The URL for your child's profile will be in the format `https://classroom.kindercare.com/accounts/xxxxxx`. The `xxxxxx` part is your child's ID.

### Authentication

The script authenticates using a `cookies.txt` file.

1.  Log in to [classroom.kindercare.com](https://classroom.kindercare.com) in your web browser.
2.  Export your cookies for the `classroom.kindercare.com` domain. There are browser extensions that can do this, such as "Get cookies.txt" for Chrome.
3.  Save the exported cookies in a file named `cookies.txt` in the same directory as the `kcsync` script.

## Usage

```bash
./kcsync [options]
```

### Options

*   `-k <child_id>`: **(Required)** Your child's ID.
*   `-c`: (Optional) Add a caption to the bottom of downloaded images. The caption includes the title and description of the activity. Requires `ImageMagick`.
*   `-i`: (Optional) Ignore the local database. Media will be downloaded, but their IDs will not be added to `id.db`. This is useful for re-downloading files.