from django.db import models

from django.db.models.signals import pre_save, post_save, post_delete
from django.core.exceptions import ValidationError
from django.dispatch import receiver
from django.conf import settings

from django.core.cache import cache

import os
import sys
import re
import json
import datetime
import subprocess
import shutil
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "proto"))
from google.protobuf import json_format
import parse_result_pb2
import thdef_pb2 as thdef
import th06_pb2 as th06
import th07_pb2 as th07
import th08_pb2 as th08
import th10_pb2 as th10
import th11_pb2 as th11
import th12_pb2 as th12
import th128_pb2 as th128
import th13_pb2 as th13
import th14_pb2 as th14
import th15_pb2 as th15
import th16_pb2 as th16
import th17_pb2 as th17
import th18_pb2 as th18
import th20_pb2 as th20


def to_base(num, b):
    numerals = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    return ((num == 0) and numerals[0]) or (
        to_base(num // b, b).lstrip(numerals[0]) + numerals[num % b]
    )


# convert player name to base 62 integer, return string
def replay_hash_code(player):
    player_int = 0
    for char in player:
        player_int += ord(char)
    hash_code = to_base(player_int % 3844, 62)
    if len(hash_code) == 1:
        return "0" + hash_code
    return hash_code


# returns 2nd character for the replay code to indicate IN FinalA/B, UFO summon, GFW full gold, and WBaWC no tokens
def route_code(route):
    match route:
        case "FinalA":
            return "A"
        case "FinalB":
            return "B"
        case "UFOs":
            return "U"
        case "Gold":
            return "G"
        case "NoToken":
            return "T"


def replay_dir(instance, filename):
    if re.match('/_\d.rpy/', filename):
        return
    if instance.category is None:
        return f"replays/tmp.rpy"
    if instance.category.type == "LNN":
        replay_hash = replay_hash_code(instance.player)
        if instance.category.route:
            s = bytearray(replay_hash, "ascii")
            s[-1] = ord(route_code(instance.category.route))
            replay_hash = s.decode("ascii")
            # replay_hash[-1] = route_code(instance.category.route)
        path = f"replays/lnn/{instance.player}/{instance.category.shot.game.code}{replay_hash}{instance.category.code}.rpy"
        rpy_id = 1
        while (Path(settings.MEDIA_ROOT) /  path).is_file():
            if rpy_id > 1:
                path = path.replace("_" + str(rpy_id - 1), "")
            path = path.replace(".rpy", "_" + str(rpy_id) + ".rpy")
            rpy_id += 1
        return path
    path = f"replays/{instance.score}/{instance.category.shot.game.code}{instance.category.code}.rpy"
    return path


def game_name(msg):
    match msg.game:
        case thdef.GameId.TH06: return "EoSD-NC" if msg.version == th06.Version.VERSION_NEW_CLASSIC else "EoSD"
        case thdef.GameId.TH07: return "PCB"
        case thdef.GameId.TH08: return "IN"
        case thdef.GameId.TH09: return "PoFV"
        case thdef.GameId.TH095: return "StB"
        case thdef.GameId.TH10: return "MoF"
        case thdef.GameId.TH11: return "SA"
        case thdef.GameId.TH12: return "UFO"
        case thdef.GameId.TH125: return "DS"
        case thdef.GameId.TH128: return "GFW"
        case thdef.GameId.TH13: return "TD"
        case thdef.GameId.TH14: return "DDC"
        case thdef.GameId.TH15: return "LoLK"
        case thdef.GameId.TH16: return "HSiFS"
        case thdef.GameId.TH17: return "WBaWC"
        case thdef.GameId.TH18: return "UM"
        case thdef.GameId.TH20: return "FW"
        case _: return ""


def difficulty_name(msg):
    match msg.difficulty:
        case thdef.Diffculty.EASY: return "Easy"
        case thdef.Diffculty.NORMAL: return "Normal"
        case thdef.Diffculty.HARD: return "Hard"
        case thdef.Diffculty.LUNATIC: return "Lunatic"
        case thdef.Diffculty.EXTRA: return "Extra"
        case thdef.Diffculty.PHANTASM: return "Phantasm" if msg.game == thdef.GameId.TH07 else ""
        case _: return ""


def shot_name(msg):
    game = game_name(msg)
    shot_id = msg.route if msg.game == thdef.GameId.TH128 else msg.shot
    shot = ShotType.objects.get(game__short_name=game, order=shot_id)
    return shot.name


def route_name(msg, category_type):
    if msg.game != thdef.GameId.TH08 or category_type != "LNN":
        return ""
    match msg.final:
        case th08.Final.FINAL_A: return "FinalA"
        case th08.Final.FINAL_B: return "FinalB"
        case _: return ""


def validate_parse_result(msg):
    """Validate a parse result message before passing it to the backend.
    """
    match msg.game:
        case thdef.GameId.TH06:
            if msg.version == th06.Version.VERSION_NEW_CLASSIC and msg.mode != th06.Mode.MODE_STANDARD:
                return False
    return True


def get_parse_result(file):
    """Retrieve the parse result message sent by thrpy.
    Returns None when an error occurs or the replay is not supported.
    """
    res = subprocess.run(["thrpy", file], capture_output=True, text=True)
    if res.stderr:
        return None
    resmsg = parse_result_pb2.ParseResult()
    json_format.Parse(res.stdout.strip(), resmsg)
    match resmsg.WhichOneof("result"):
        case "result06": return resmsg.result06
        case "result07": return resmsg.result07
        case "result08": return resmsg.result08
        case "result09": return resmsg.result09
        case "result10": return resmsg.result10
        case "result11": return resmsg.result11
        case "result12": return resmsg.result12
        case "result128": return resmsg.result128
        case "result13": return resmsg.result13
        case "result14": return resmsg.result14
        case "result15": return resmsg.result15
        case "result16": return resmsg.result16
        case "result17": return resmsg.result17
        case "result18": return resmsg.result18
        case "result20": return resmsg.result20
        case _: return None


class Webhook(models.Model):
    name = models.CharField(max_length=128, unique=True)
    url = models.URLField(max_length=128, unique=True)
    active = models.BooleanField(default=True)
    trigger_on_save = models.BooleanField(default=True)
    trigger_on_delete = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Game(models.Model):
    full_name = models.CharField(max_length=128)
    short_name = models.CharField(max_length=16, unique=True)
    code = models.CharField(blank=True, max_length=16)
    number = models.FloatField(default=0)
    release_date = models.DateField(null=True)

    def __str__(self):
        return self.short_name


class ShotType(models.Model):
    class Meta:
        ordering = ["order"]

    name = models.CharField(max_length=128)
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="shots")
    order = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.game} {self.name}"


class Category(models.Model):
    class Meta:
        verbose_name_plural = "categories"

    class CategoryType(models.TextChoices):
        lnn = "LNN"
        score = "Score"

    class Difficulty(models.TextChoices):
        easy = "Easy"
        normal = "Normal"
        hard = "Hard"
        lunatic = "Lunatic"
        extra = "Extra"
        phantasm = "Phantasm"

    class Region(models.TextChoices):
        western = "Western"
        eastern = "Eastern"

    type = models.CharField(choices=CategoryType, max_length=32)
    shot = models.ForeignKey(
        ShotType, on_delete=models.CASCADE, related_name="categories"
    )
    route = models.CharField(blank=True, max_length=16)
    difficulty = models.CharField(choices=Difficulty.choices, max_length=32)
    code = models.CharField(blank=True, max_length=16)
    region = models.CharField(
        max_length=16, choices=Region.choices, default=Region.eastern
    )

    def __str__(self):
        return f'{"(" + self.region + ") " if self.region == "Western" else ""}{self.shot} {self.route} {self.difficulty} {self.type}'


class Replay(models.Model):
    if os.path.exists("thrpy-parser/node_modules"):
        category = models.ForeignKey(
            Category, blank=True, null=True, on_delete=models.CASCADE, related_name="replays", help_text="If a replay file is included, the category will be set automatically."
        )
    else:
        category = models.ForeignKey(
            Category, on_delete=models.CASCADE, related_name="replays"
        )
    if os.path.exists("thrpy-parser/node_modules"):
        date = models.DateField(blank=True,null=True, help_text="If a replay file is included, the date will be set automatically.")
    else:
        date = models.DateField(blank=True,null=True)
    submitted_date = models.DateField(auto_now=True)
    player = models.CharField(max_length=128)
    replay = models.FileField(blank=True, upload_to="replays/tmp/")
    video = models.URLField(blank=True, max_length=256)
    if os.path.exists("thrpy-parser/node_modules"):
        score = models.BigIntegerField(default=0, help_text="If a replay file is included, the score will be set automatically.")
    else:
        score = models.BigIntegerField(default=0)
    verified = models.BooleanField(default=True)
    historical = models.BooleanField(default=False)

    def __str__(self):
        prefix = ""
        if self.historical == True:
            prefix = "(Historical) "
        elif self.verified == False:
            prefix = "(Unverified) "
        return f'{prefix}{self.category} by {self.player} from {self.submitted_date}'

    def clean(self):
        if self.pk:
            instance = Replay.objects.get(pk=self.pk)
            if self.date is None and instance.date is not None:
                raise ValidationError("Date cannot be removed")

            if self.category is None:
                raise ValidationError("Category cannot be removed")

            if self.replay != "" and instance.replay != "" and not Path(instance.replay.path).is_file():
                raise ValidationError("The currently saved replay was not found. Please clear the replay first")
            elif self.replay == "" and instance.replay != "" and Path(instance.replay.path).is_file():
                raise ValidationError("Cannot clear the replay without deleting the run itself")
        else:
            if self.score == 0 and self.category is not None and self.category.shot.game.short_name == "EoSD-NC":
                raise ValidationError("New Classic replay: please manually set the score")
            if (self.replay == "" or self.category is not None and self.category.shot.game.short_name == "EoSD-NC") and self.date is None and self.category.region == Category.Region.eastern:
                raise ValidationError("This replay requires a date")

        if self.replay == "" and self.category is None:
            raise ValidationError("This replay requires a category")

    class Meta:
        indexes = [
            models.Index(
                fields=["category_id", "-score", "submitted_date"],
                name="replay_highscore_idx",
            ),
        ]


LNN_MAINTAINERS_GROUP = "LNN Maintainers"


# if there are no higher scores, this score is WR, thus set Historical
@receiver(pre_save, sender=Replay)
def replay_pre_save_handler(sender, instance, **kwargs):
    if instance.replay == "":
        if instance.video != "":
            instance.verified = True

        if instance.category.shot.game.short_name == "UDoALG":
            instance.score = 0

        if instance.category.region == Category.Region.eastern and instance.category.type == "Score" and instance.verified == True and instance.historical == False:
            higher_scores = Replay.objects.filter(category=instance.category, verified=True, score__gt=instance.score)
            higher_scores = higher_scores.count()
            if higher_scores == 0:
                instance.historical = True
    # temporary category to be able to save the replay
    elif instance.category is None or instance.category == "":
        groups = set(instance._current_user.groups.values_list("name", flat=True))
        is_lnn_maintainer = LNN_MAINTAINERS_GROUP in groups
        instance.category = Category.objects.get(code="dummy_lnn") if is_lnn_maintainer else Category.objects.get(code="dummy")


@receiver(post_save, sender=Replay)
def replay_post_save_handler(sender, instance, created, **kwargs):
    if instance.replay == "":
        return

    if shutil.which("./thrpy") is not None:
        msg = get_parse_result(instance.replay.path)
        if msg is None or not validate_parse_result(msg):
            Replay.objects.filter(pk=instance.pk).delete()
            return

        if instance.date is None:
            instance.date = msg.timestamp.ToDatetime()
            Replay.objects.bulk_update([instance], ["date"])

        if instance.score == 0:
            instance.score = msg.score
            Replay.objects.bulk_update([instance], ["score"])

        # if temporary category, assume LNN for LNN maintainers, otherwise assume Score
        if instance.category == Category.objects.get(code="dummy") or instance.category == Category.objects.get(code="dummy_lnn"):
            groups = set(instance._current_user.groups.values_list("name", flat=True))
            is_lnn_maintainer = LNN_MAINTAINERS_GROUP in groups
            category_type = "LNN" if is_lnn_maintainer else "Score"
            game = game_name(msg)
            diff = difficulty_name(msg)
            shottype = shot_name(msg)
            shot = ShotType.objects.get(game__short_name=game, name=shottype)
            route = route_name(msg, category_type)
            instance.category = Category.objects.get(type=category_type, region=Category.Region.eastern, difficulty=diff, shot=shot, route=route)
            Replay.objects.bulk_update([instance], ["category"])

    elif instance.category.shot.game.short_name == "UDoALG" and instance.score > 0:
        instance.score = 0
        Replay.objects.bulk_update([instance], ["score"])

    instance.verified = True
    Replay.objects.bulk_update([instance], ["verified"])

    if instance.category.region == Category.Region.eastern and instance.category.type == "Score" and instance.verified == True and instance.historical == False:
        higher_scores = Replay.objects.filter(category=instance.category, verified=True, score__gt=instance.score)
        higher_scores = higher_scores.count()
        if higher_scores == 0:
            instance.historical = True
            Replay.objects.bulk_update([instance], ["historical"])
    
    # move the temporary replay to the correct path
    old_path = Path(instance.replay.path)
    new_path = Path(replay_dir(instance, ""))
    os.renames(old_path, Path(settings.MEDIA_ROOT) / new_path)
    instance.replay.name = str(new_path)
    Replay.objects.bulk_update([instance], ["replay"])


@receiver(post_delete, sender=Replay)
def replay_delete_handler(sender, instance, **kwargs):
    if instance.replay == "":
        return
    path = Path(instance.replay.path)
    try:
        os.remove(path)
    except OSError:
        pass


def change_api_updated_at(sender=None, instance=None, *args, **kwargs):
    cache.set("api_updated_at_timestamp", datetime.datetime.utcnow())


for model in [Category, Game, ShotType, Replay]:
    post_save.connect(receiver=change_api_updated_at, sender=model)
    post_delete.connect(receiver=change_api_updated_at, sender=model)
