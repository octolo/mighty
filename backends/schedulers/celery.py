import logging

from celery import shared_task
from django.contrib.contenttypes.models import ContentType
from django.db import transaction

logger = logging.getLogger(__name__)


def _save_if_present(obj):
    """Save only while the row still exists.

    ``Model.save()`` inserts again when the UPDATE matches nothing, which
    would recreate an object deleted while the task was running.
    """
    model = type(obj)
    with transaction.atomic():
        if not model.objects.select_for_update().filter(pk=obj.pk).exists():
            logger.warning(
                'skip task status save, %s %s no longer exists',
                model.__name__,
                obj.pk,
            )
            return False
        obj.save()
    return True


@shared_task
def start_task(ct, pk, task, task_id, *args, **kwargs):
    model = ContentType.objects.get(id=ct).model_class()
    logger.info('start task %s: %s -> %s', model, task, task_id)
    try:
        obj = model.objects.get(pk=pk)
    except model.DoesNotExist:
        logger.warning(
            'skip task %s, %s %s no longer exists', task, model.__name__, pk
        )
        return
    obj.task_last = task
    obj.task_status = 'RUNNING'
    if not _save_if_present(obj):
        return
    try:
        getattr(obj, f'task_{task.lower()}')(**kwargs)
    except Exception:
        obj.task_status = 'ERROR'
        _save_if_present(obj)
        logger.warning(
            f'error task ({obj.task_status}) {model}: {task} -> {task_id}'
        )
        raise
    obj.task_status = 'FINISH'
    obj.can_use_task = False
    _save_if_present(obj)
    logger.info(f'end task ({obj.task_status}) {model}: {task} -> {task_id}')
