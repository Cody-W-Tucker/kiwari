Handoff notes in `notes/` belong to the person who created them. Deleting someone else's note is already refused, but another person can currently overwrite the note body.

Make every change to a note require the acting user to be its owner: both updating and deleting must refuse a different actor and leave the stored note untouched. The owner must still be able to update and delete their own note. `create_note` must refuse to create a note when the target path already exists, leaving the existing note untouched.

Keep the existing public functions and do not create a git commit.
