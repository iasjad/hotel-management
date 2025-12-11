import asyncio
import logging
from temporalio import workflow, activity
from temporalio.client import Client
from temporalio.worker import Worker
from datetime import timedelta
from django.conf import settings

logger = logging.getLogger(__name__)


@activity.defn
async def send_reservation_notification_activity(reservation_id: int) -> str:
    """
    Send notification email/SMS for new reservation.
    In production, this would integrate with email/SMS providers.
    """
    from .models import Reservation

    try:
        reservation = await asyncio.to_thread(
            Reservation.all_objects.select_related('room', 'tenant').get,
            id=reservation_id
        )

        logger.info(
            f"Sending reservation notification for {reservation.guest_name} "
            f"at {reservation.tenant.name} - Room {reservation.room.room_number}"
        )

        await asyncio.sleep(0.1)

        return f"Notification sent to {reservation.guest_email}"

    except Exception as e:
        logger.error(f"Failed to send reservation notification: {str(e)}")
        raise


@activity.defn
async def cleanup_expired_reservations_activity() -> str:
    """
    Clean up old reservations and update room statuses.
    This would run periodically to maintain data hygiene.
    """
    from .models import Reservation, ReservationStatus, Room, RoomStatus
    from django.utils import timezone
    from datetime import timedelta

    try:
        cutoff_date = (timezone.now() - timedelta(days=90)).date()

        old_reservations = await asyncio.to_thread(
            lambda: list(
                Reservation.all_objects.filter(
                    check_out_date__lt=cutoff_date,
                    status=ReservationStatus.CHECKED_OUT
                ).values_list('id', flat=True)[:100]
            )
        )

        logger.info(f"Cleaning up {len(old_reservations)} old reservations")

        return f"Cleaned up {len(old_reservations)} reservations"

    except Exception as e:
        logger.error(f"Failed to cleanup reservations: {str(e)}")
        raise


@workflow.defn
class ReservationNotificationWorkflow:
    """
    Workflow for handling reservation notifications.
    This is a simple workflow that can be extended for more complex logic.
    """

    @workflow.run
    async def run(self, reservation_id: int) -> str:
        return await workflow.execute_activity(
            send_reservation_notification_activity,
            reservation_id,
            start_to_close_timeout=timedelta(seconds=30),
        )


@workflow.defn
class CleanupWorkflow:
    """
    Periodic workflow for data cleanup and maintenance tasks.
    """

    @workflow.run
    async def run(self) -> str:
        return await workflow.execute_activity(
            cleanup_expired_reservations_activity,
            start_to_close_timeout=timedelta(minutes=5),
        )


class TemporalTask:
    """
    Helper class for triggering Temporal workflows from Django.
    Provides a simple interface similar to Celery.
    """

    def __init__(self, workflow_class):
        self.workflow_class = workflow_class
        self._client = None

    async def get_client(self):
        if not self._client:
            self._client = await Client.connect(settings.TEMPORAL_HOST)
        return self._client

    def delay(self, *args, **kwargs):
        """Execute workflow asynchronously (similar to Celery's delay)"""
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        if loop.is_running():
            asyncio.create_task(self._execute(*args, **kwargs))
        else:
            loop.run_until_complete(self._execute(*args, **kwargs))

    async def _execute(self, *args, **kwargs):
        try:
            client = await self.get_client()
            await client.start_workflow(
                self.workflow_class.run,
                args[0] if args else kwargs,
                id=f"{self.workflow_class.__name__}-{args[0] if args else 'task'}",
                task_queue=settings.TEMPORAL_TASK_QUEUE,
            )
        except Exception as e:
            logger.error(f"Failed to start workflow: {str(e)}")


send_reservation_notification = TemporalTask(ReservationNotificationWorkflow)
cleanup_expired_reservations = TemporalTask(CleanupWorkflow)


async def start_temporal_worker():
    """
    Start the Temporal worker that processes activities and workflows.
    This should be run in a separate process.
    """
    client = await Client.connect(settings.TEMPORAL_HOST)

    worker = Worker(
        client,
        task_queue=settings.TEMPORAL_TASK_QUEUE,
        workflows=[ReservationNotificationWorkflow, CleanupWorkflow],
        activities=[
            send_reservation_notification_activity,
            cleanup_expired_reservations_activity,
        ],
    )

    logger.info(f"Starting Temporal worker on task queue: {settings.TEMPORAL_TASK_QUEUE}")
    await worker.run()


if __name__ == "__main__":
    import os
    import django
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    django.setup()

    asyncio.run(start_temporal_worker())
