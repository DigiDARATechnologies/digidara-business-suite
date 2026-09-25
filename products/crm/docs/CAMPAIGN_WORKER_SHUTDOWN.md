# Campaign Worker Graceful Shutdown Implementation

## Overview

The campaign worker now implements proper graceful shutdown with MySQL lock management to ensure safe termination during campaign processing.

## Implementation Details

### 1. MySQL Lock Management

**Context Manager Pattern**: The campaign worker uses a context manager for MySQL lock acquisition and release:

```python
@contextmanager
def campaign_lock(app):
    """Context manager for MySQL campaign worker lock with proper cleanup"""
    # Acquires GET_LOCK('digidara_campaign_worker', 0)
    # Ensures proper RELEASE_LOCK() in finally block
    # Handles connection cleanup
```

**Benefits**:
- Automatic lock release even if exceptions occur
- Proper connection cleanup
- Prevents lock leaks

### 2. Graceful Shutdown Handler

**Signal Handling**: The worker responds to SIGTERM and SIGINT signals:

```python
def graceful_shutdown(signum, frame):
    """Handle shutdown signals gracefully"""
    worker_state.request_shutdown()
    # Wait for current processing to complete (30s timeout)
    # Log shutdown status
```

**Features**:
- Separate thread for shutdown logic (avoids signal handler blocking)
- 30-second timeout for current processing completion
- Proper state management

### 3. Worker State Management

**Thread-Safe State Tracking**:

```python
class WorkerState:
    def __init__(self):
        self.running = True
        self.shutdown_requested = False
        self.currently_processing = False
        self.processing_lock = threading.Lock()
        self.shutdown_complete = threading.Event()
```

**Capabilities**:
- Thread-safe state transitions
- Processing state tracking
- Shutdown completion signaling
- Wait-for-completion mechanism

### 4. Docker Compose Configuration

**Graceful Shutdown Settings**:

```yaml
campaign-worker:
  command: ["python", "run_campaigns.py"]
  stop_signal: SIGTERM
  stop_grace_period: 30s
```

**Configuration**:
- `stop_signal: SIGTERM` - Send SIGTERM for graceful shutdown
- `stop_grace_period: 30s` - Allow 30 seconds for graceful shutdown

## Shutdown Sequence

### Normal Shutdown Flow

1. **Signal Received**: Docker sends SIGTERM to container
2. **Signal Handler**: Threaded handler processes shutdown request
3. **State Update**: Worker state set to shutdown_requested
4. **Processing Check**: If currently processing campaigns:
   - Wait up to 30 seconds for completion
   - Log completion status
5. **Loop Exit**: Main worker loop exits
6. **Lock Release**: MySQL GET_LOCK released automatically
7. **Connection Cleanup**: Database connections closed properly
8. **Process Exit**: Clean exit with status code

### Forced Shutdown (Timeout)

If shutdown timeout (30s) is reached:
- Worker forces exit
- MySQL lock released by MySQL server on connection close
- Logs warning about forced shutdown

## Operational Benefits

### 1. Data Integrity
- Campaigns won't be left in inconsistent state
- Database transactions properly committed/rolled back
- No duplicate campaign sends due to incomplete processing

### 2. Lock Safety
- MySQL GET_LOCK prevents multiple workers
- Automatic lock release prevents lock leaks
- Connection cleanup prevents resource exhaustion

### 3. Deployment Safety
- Zero-downtime deployments possible
- Workers complete current work before shutdown
- New workers can acquire lock after proper release

### 4. Monitoring & Debugging
- Detailed logging of shutdown process
- Clear indication of lock acquisition/release
- State tracking for operational visibility

## Configuration Options

### Environment Variables

```env
# Campaign worker configuration
CAMPAIGN_SEND_ENABLED=1
CAMPAIGN_WORKER_INTERVAL_SECONDS=5
CAMPAIGN_BATCH_SIZE=25
CAMPAIGN_MAX_RETRIES=3
CAMPAIGN_DELAY_MS=500
```

### Docker Compose Settings

```yaml
campaign-worker:
  stop_signal: SIGTERM          # Signal for graceful shutdown
  stop_grace_period: 30s        # Time allowed for graceful shutdown
  restart: unless-stopped       # Auto-restart policy
```

## Monitoring Shutdown

### Log Indicators

**Successful Shutdown**:
```
INFO Received SIGTERM signal, initiating graceful shutdown...
INFO Waiting for current campaign processing to complete...
INFO Current processing completed gracefully
INFO Campaign worker shutdown complete
```

**Forced Shutdown**:
```
INFO Received SIGTERM signal, initiating graceful shutdown...
INFO Waiting for current campaign processing to complete...
WARNING Shutdown timeout reached, forcing exit
```

**Lock Issues**:
```
ERROR another campaign worker owns the database lock; exiting
INFO MySQL campaign worker lock released (result: 1)
```

### Health Monitoring

The campaign worker can be monitored via:
- Container restart status
- Log patterns for shutdown messages
- MySQL lock status: `SELECT IS_USED_LOCK('digidara_campaign_worker')`

## Testing Shutdown

### Manual Testing

```bash
# Start campaign worker
docker compose up -d campaign-worker

# Monitor logs
docker logs -f crm-campaign-worker-1

# Trigger graceful shutdown
docker compose stop campaign-worker

# Check for proper shutdown sequence in logs
```

### Load Testing

```bash
# Start a campaign with many recipients
# Then trigger shutdown during processing
docker compose stop campaign-worker

# Verify campaign integrity:
# - No duplicate sends
# - Proper recipient status updates
# - No database locks remaining
```

## Troubleshooting

### Lock Not Released

**Symptoms**: New worker can't acquire lock
**Diagnosis**: 
```sql
SELECT IS_USED_LOCK('digidara_campaign_worker');
```
**Solution**: 
```sql
SELECT RELEASE_LOCK('digidara_campaign_worker');
```

### Worker Not Responding to Shutdown

**Symptoms**: Worker doesn't exit after stop command
**Diagnosis**: Check logs for processing state
**Solution**: 
- Increase stop_grace_period if processing takes longer
- Force with SIGKILL: `docker compose kill campaign-worker`

### Processing Completes But Worker Hangs

**Symptoms**: Logs show processing complete but worker doesn't exit
**Diagnosis**: Check shutdown_complete event
**Solution**: The 30-second timeout should handle this; review WorkerState logic

## Migration from Old Implementation

### Previous Implementation Issues

1. **Basic signal handling** - No wait for completion
2. **Manual lock management** - Potential for lock leaks
3. **No state tracking** - Hard to debug shutdown issues
4. **No timeout protection** - Could hang indefinitely

### New Implementation Benefits

1. **Context manager** - Automatic cleanup
2. **Thread-safe state** - Reliable state tracking
3. **Graceful timeout** - Protected against hangs
4. **Better logging** - Operational visibility

### Rollback Plan

If issues occur, rollback to previous implementation:
```bash
git checkout HEAD~1 backend/run_campaigns.py
docker compose restart campaign-worker
```

## Performance Impact

### Minimal Overhead

- State management: Negligible (thread-safe operations)
- Lock context manager: No additional overhead
- Signal handling: Minimal (threaded approach)

### Shutdown Time

- Idle worker: < 1 second
- Processing worker: Up to 30 seconds (configurable)
- Force shutdown: Immediate (SIGKILL)

## Future Enhancements

### Potential Improvements

1. **Progress Reporting**: Report processing progress during shutdown
2. **Checkpoint System**: Save processing state for resume capability
3. **Dynamic Timeout**: Adjust timeout based on processing load
4. **Metrics Export**: Export shutdown metrics to monitoring system

### Integration Points

- Integration with campaign management UI
- Real-time shutdown status in admin dashboard
- Alerting for forced shutdowns

## Configuration Examples

### Development Environment
```yaml
campaign-worker:
  stop_grace_period: 10s  # Faster shutdown for dev
  environment:
    CAMPAIGN_WORKER_INTERVAL_SECONDS: 2  # More frequent polling
```

### Production Environment
```yaml
campaign-worker:
  stop_grace_period: 60s  # Longer timeout for large campaigns
  environment:
    CAMPAIGN_WORKER_INTERVAL_SECONDS: 5  # Standard polling
    CAMPAIGN_BATCH_SIZE: 50  # Larger batches
```

## Conclusion

The campaign worker now implements robust graceful shutdown with proper MySQL lock management, ensuring data integrity and operational safety during deployments and maintenance operations.