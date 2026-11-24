# When something fails unexpectedly

Sometimes the app hits a bug it did not expect, in a screen action or in a background job. It tells you in two places.

## What you see

- **On the screen:** the action fails with a generic message and a **reference**, a long ID. The message never shows details from the failure, because those can contain amounts or other sensitive values.
- **In Notifications:** an **Unexpected error** notification appears with severity "error". It says where it went wrong (for example `POST /api/v1/...` or the name of a job) and shows the same full reference.

## Using the reference

The reference is the ID of that request (or, for a background job, of that job run) in the app's logs. To investigate, search the logs for it (`docker compose logs api`, or the terminal under `make dev`). The log entry has the full technical detail. Logs never hold amounts, prices or quantities.

## Repeats

If the same fault happens again within an hour of its notification, no new notification is added. The existing one counts it as another occurrence. After that hour, a repeat raises a fresh notification. Two different faults raise separate notifications.

## Good to know

- If the app cannot even record the notification (for example the database is down), you still get the error on screen and the details go to the log.
- If two failures of the same fault hit at the same moment, you still get one notification, and both count as occurrences.
- A failure in a background job is reported the same way, with the job name as the place.
