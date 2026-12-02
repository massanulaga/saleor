from django.db import models


class GiftCardType(models.TextChoices):
    BIRTHDAY = "birthday", "Birthday"
    NEW_BORN = "new_born", "New born"
    CELEBRATION = "celebration", "Celebration"
    WEDDING = "wedding", "Wedding"
