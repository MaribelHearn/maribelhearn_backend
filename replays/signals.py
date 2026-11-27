from .models import Replay, Webhook, Category, replay_dir

from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.conf import settings
from urllib.parse import quote

from .tasks import execute_webhook

from django_q.tasks import async_task

import inspect


@receiver(post_save, sender=Replay, dispatch_uid="webhooks_signal_save")
def send_discord_webhook_save(sender, instance: Replay, created, **kwargs):
    # replay was not saved due to an error
    if instance.category.region == "Western":
        return

    webhooks = Webhook.objects.filter(active=True, trigger_on_save=True)
    new_wr = False

    for frame_record in inspect.stack():
        if frame_record[3] == "get_response":
            request = frame_record[0].f_locals["request"]
            break
    else:
        request = ""

    wr = Replay.objects.filter(category=instance.category, verified=True).order_by('-score')[0]
    if created and instance.category.type == "Score" and instance.score == wr.score and instance.verified == True:
        title = "❗New World Record❗"
        new_wr = True
    else:
        if instance.category.type == "Score":
            title = "Score "
        else:
            title = "LNN "

        if created:
            title += "added"
        else:
            title += "updated"

    for webhook in webhooks:
        data = {}
        prefix = ""
        if not new_wr and instance.historical == True:
            prefix = "(Historical) "
        elif instance.verified == False:
            prefix = "(Unverified) "
        data["Category"] = prefix + str(instance.category).replace("Lunatic LNN", "LNN")
        data["Player"] = instance.player
        if instance.category.type == Category.CategoryType.score:
            data["Score"] = f"{instance.score:,d}"

        if instance.video != "":
            data["Video"] = instance.video
        data["Date"] = str(instance.date)

        if instance.replay != "":
            name =  instance.replay.path.split('/replays')[1]
            url = settings.MEDIA_URL + quote('replays' + name)
            data["Replay"] = url

        if request.user != "" and created:
            data["Created by"] = request.user.username
        elif request.user != "":
            data["Updated by"] = request.user.username

        async_task(execute_webhook, webhook.url, title, data)


@receiver(post_delete, sender=Replay, dispatch_uid="webhooks_signal_delete")
def send_discord_webhook_delete(sender, instance: Replay, **kwargs):
    # replay was not saved due to an error
    if instance.category.region == "Western":
        return

    webhooks = Webhook.objects.filter(active=True, trigger_on_delete=True)

    for frame_record in inspect.stack():
        if frame_record[3] == "get_response":
            request = frame_record[0].f_locals["request"]
            break
    else:
        request = ""

    for webhook in webhooks:
        data = {}
        prefix = ""
        if instance.historical == True:
            prefix = "(Historical) "
        elif instance.verified == False:
            prefix = "(Unverified) "
        data["Category"] = prefix + str(instance.category).replace("Lunatic LNN", "LNN")
        data["Player"] = instance.player

        if instance.category.type == Category.CategoryType.score:
            data["Score"] = f"{instance.score:,d}"

        data["Date"] = str(instance.date)

        if request.user != "":
            data["Deleted by"] = request.user.username

        async_task(execute_webhook, webhook.url, "Replay deleted", data)
