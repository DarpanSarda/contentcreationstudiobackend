# Scheduled Publishing Feature

## Overview

The scheduled publishing feature allows users to schedule content for automatic publication to multiple platforms at a specified future time. The system uses a background scheduler service that periodically checks for due publications and executes them automatically.

## Architecture

### Components

1. **Database Table**: `scheduled_publications`
   - Stores scheduled publication records
   - Tracks status, platforms, settings, and timing

2. **REST API Endpoints**: `/publishing/schedule`, `/publishing/scheduled`, etc.
   - Create, read, update, and cancel scheduled publications
   - Manual scheduler trigger for testing

3. **Background Scheduler Service**: `SchedulerService`
   - Runs continuously in the background
   - Checks for due publications every 60 seconds
   - Automatically publishes content at scheduled time

4. **Publishing Agent Integration**
   - Uses existing `PublishingAgent` for actual publishing
   - Supports all configured platforms (WordPress, etc.)

## API Endpoints

### 1. Schedule a Publication

**POST** `/publishing/schedule`

Schedule content for future publishing.

**Request Body:**
```json
{
  "content_id": 123,
  "platforms": ["wordpress", "medium"],
  "scheduled_time": "2024-12-31T10:00:00Z",
  "settings": {
    "wordpress": {
      "status": "publish",
      "categories": [1, 2],
      "tags": ["tech", "ai"]
    }
  }
}
```

**Response:**
```json
{
  "message": "Publication scheduled successfully",
  "schedule_id": 45,
  "content_id": 123,
  "platforms": ["wordpress", "medium"],
  "scheduled_time": "2024-12-31T10:00:00Z"
}
```

**Validation:**
- `scheduled_time` must be in ISO 8601 format
- `scheduled_time` must be in the future
- At least one platform must be specified
- Content must exist and belong to the user

---

### 2. Get Scheduled Publications

**GET** `/publishing/scheduled?status_filter=scheduled&limit=20`

Retrieve list of scheduled publications for the authenticated user.

**Query Parameters:**
- `status_filter` (optional): Filter by status (`scheduled`, `published`, `cancelled`, `failed`)
- `limit` (optional, default: 20): Maximum number of results

**Response:**
```json
{
  "scheduled": [
    {
      "id": 45,
      "content_id": 123,
      "content_title": "My Article Title",
      "platforms": ["wordpress"],
      "scheduled_time": "2024-12-31T10:00:00Z",
      "status": "scheduled",
      "settings": {},
      "created_at": "2024-12-20T08:00:00Z",
      "published_at": null
    }
  ],
  "total": 1
}
```

---

### 3. Update Scheduled Publication

**PUT** `/publishing/scheduled/{schedule_id}`

Update a scheduled publication (only allowed for `scheduled` status).

**Request Body:**
```json
{
  "scheduled_time": "2024-12-31T14:00:00Z",
  "platforms": ["wordpress", "medium"],
  "settings": {
    "wordpress": {
      "status": "draft"
    }
  }
}
```

**Response:**
```json
{
  "message": "Scheduled publication updated",
  "schedule_id": 45,
  "scheduled_time": "2024-12-31T14:00:00Z",
  "platforms": ["wordpress", "medium"],
  "status": "scheduled"
}
```

**Restrictions:**
- Cannot update publications with status `published` or `cancelled`
- New `scheduled_time` must be in the future

---

### 4. Cancel Scheduled Publication

**DELETE** `/publishing/scheduled/{schedule_id}`

Cancel a scheduled publication.

**Response:**
```json
{
  "message": "Scheduled publication cancelled",
  "schedule_id": 45
}
```

**Restrictions:**
- Can only cancel publications with status `scheduled`

---

### 5. Manual Scheduler Trigger

**POST** `/publishing/scheduled/run-now`

Manually trigger the scheduler to process due publications (useful for testing).

**Response:**
```json
{
  "message": "Scheduler run completed",
  "processed": 3
}
```

## Database Schema

```sql
CREATE TABLE scheduled_publications (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content_id INTEGER NOT NULL REFERENCES content(id) ON DELETE CASCADE,
    platforms JSONB NOT NULL DEFAULT '[]',
    scheduled_time TIMESTAMP NOT NULL,
    settings JSONB DEFAULT '{}',
    status VARCHAR(20) NOT NULL DEFAULT 'scheduled',
    published_at TIMESTAMP,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    CONSTRAINT valid_status CHECK (status IN ('scheduled', 'published', 'cancelled', 'failed')),
    CONSTRAINT future_schedule CHECK (scheduled_time > created_at)
);
```

### Status Values

- **scheduled**: Publication is scheduled and waiting
- **published**: Publication was successfully published
- **cancelled**: User cancelled the scheduled publication
- **failed**: Publishing failed (error stored in `error_message`)

## Background Scheduler

### How It Works

1. **Startup**: Scheduler starts automatically when FastAPI application starts
2. **Polling**: Every 60 seconds, checks database for publications where:
   - `status = 'scheduled'`
   - `scheduled_time <= NOW()`
3. **Publishing**: For each due publication:
   - Calls `PublishingAgent.publish()` with stored settings
   - Updates status based on result (`published` or `failed`)
   - Stores error message if failed
4. **Shutdown**: Scheduler stops gracefully when application shuts down

### Configuration

The scheduler check interval can be configured in `SchedulerService`:

```python
# Default: 60 seconds
scheduler = SchedulerService(check_interval=60)
```

### Logging

The scheduler logs all activities:
- `INFO`: Service start/stop, publications processed
- `ERROR`: Publishing failures, database errors
- `DEBUG`: Detailed operation logs

## Usage Examples

### Example 1: Schedule a Blog Post

```python
import requests

# Schedule publication for tomorrow at 9 AM
response = requests.post(
    "http://localhost:8000/publishing/schedule",
    headers={"Authorization": "Bearer YOUR_TOKEN"},
    json={
        "content_id": 123,
        "platforms": ["wordpress"],
        "scheduled_time": "2024-12-21T09:00:00Z",
        "settings": {
            "wordpress": {
                "status": "publish",
                "categories": [1],
                "tags": ["news", "tech"]
            }
        }
    }
)

schedule_id = response.json()["schedule_id"]
print(f"Scheduled publication: {schedule_id}")
```

### Example 2: View Upcoming Publications

```python
# Get all scheduled publications
response = requests.get(
    "http://localhost:8000/publishing/scheduled?status_filter=scheduled",
    headers={"Authorization": "Bearer YOUR_TOKEN"}
)

for pub in response.json()["scheduled"]:
    print(f"{pub['content_title']} -> {pub['scheduled_time']}")
```

### Example 3: Reschedule a Publication

```python
# Change publication time
requests.put(
    f"http://localhost:8000/publishing/scheduled/{schedule_id}",
    headers={"Authorization": "Bearer YOUR_TOKEN"},
    json={
        "scheduled_time": "2024-12-21T14:00:00Z"
    }
)
```

### Example 4: Cancel a Scheduled Publication

```python
# Cancel the scheduled publication
requests.delete(
    f"http://localhost:8000/publishing/scheduled/{schedule_id}",
    headers={"Authorization": "Bearer YOUR_TOKEN"}
)
```

## Error Handling

### Common Errors

1. **Invalid datetime format**
   - Status: 400
   - Message: "Invalid datetime format. Use ISO format (e.g., 2024-12-31T10:00:00Z)"

2. **Past scheduled time**
   - Status: 400
   - Message: "Scheduled time must be in the future"

3. **Content not found**
   - Status: 404
   - Message: "Content not found"

4. **No platforms specified**
   - Status: 400
   - Message: "At least one platform must be specified"

5. **Publishing failure**
   - Status: Updates to `failed` in database
   - Error message stored in `error_message` field

## Monitoring

### Check Scheduler Status

The scheduler logs its status on application startup:
```
INFO: Scheduler service started (check interval: 60s)
```

### Monitor Scheduled Publications

Query the database to see upcoming publications:
```sql
SELECT id, content_id, scheduled_time, status
FROM scheduled_publications
WHERE status = 'scheduled'
ORDER BY scheduled_time ASC;
```

### Check Failed Publications

```sql
SELECT id, content_id, error_message
FROM scheduled_publications
WHERE status = 'failed';
```

## Best Practices

1. **Timezone Awareness**: Always use UTC for `scheduled_time`
2. **Platform Credentials**: Ensure platform credentials are configured before scheduling
3. **Content Validation**: Verify content exists and is complete before scheduling
4. **Error Monitoring**: Regularly check for failed publications and investigate errors
5. **Testing**: Use the manual trigger endpoint (`/scheduled/run-now`) for testing

## Troubleshooting

### Publications Not Publishing

1. Check scheduler is running:
   ```bash
   # Look for startup log message
   grep "Scheduler service started" app.log
   ```

2. Verify publication status:
   ```sql
   SELECT * FROM scheduled_publications WHERE id = {schedule_id};
   ```

3. Check for errors in logs:
   ```bash
   grep "Error in scheduler" app.log
   ```

### Publishing Failed

1. Check error message in database:
   ```sql
   SELECT error_message FROM scheduled_publications WHERE id = {schedule_id};
   ```

2. Verify platform credentials are configured
3. Test manual publishing to the same platform
4. Check platform API status

## Future Enhancements

Potential improvements for the scheduled publishing feature:

1. **Retry Logic**: Automatic retry for failed publications
2. **Notification System**: Email/SMS notifications when publications succeed/fail
3. **Recurring Schedules**: Support for recurring publications (daily, weekly, etc.)
4. **Time Zone Support**: Allow users to specify time zones
5. **Preview**: Preview how content will look before scheduling
6. **Analytics**: Track scheduled publication performance metrics
7. **Bulk Scheduling**: Schedule multiple pieces of content at once
8. **Calendar View**: Visual calendar showing scheduled publications
