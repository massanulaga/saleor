import graphene
from django.core.exceptions import ValidationError

from ....checkout.actions import call_checkout_event
from ....checkout.error_codes import CheckoutErrorCode
from ....webhook.event_types import WebhookEventAsyncType
from ...core import ResolveInfo
from ...core.context import SyncWebhookControlContext
from ...core.descriptions import ADDED_IN_324
from ...core.doc_category import DOC_CATEGORY_CHECKOUT
from ...core.mutations import BaseMutation
from ...core.types import CheckoutError
from ...core.utils import WebhookEventInfo
from ...plugins.dataloaders import get_plugin_manager_promise
from ..enums import GiftCardTypeEnum
from ..types import Checkout

GIFT_MESSAGE_MAX_LENGTH = 300


class CheckoutGiftMessageUpdateInput(graphene.InputObjectType):
    gift_message = graphene.String(
        description=(
            "Gift message, up to 300 characters with no line breaks. "
            "Null or an empty string clears it. Omit to keep the current value."
        ),
    )
    gift_card_type = graphene.InputField(
        GiftCardTypeEnum,
        description="Gift card type. Null clears it. Omit to keep the current value.",
    )


class CheckoutGiftMessageUpdate(BaseMutation):
    checkout = graphene.Field(Checkout, description="An updated checkout.")

    class Arguments:
        id = graphene.ID(
            description="The checkout's ID.",
            required=True,
        )
        input = CheckoutGiftMessageUpdateInput(
            description="Fields to set or clear on the checkout.",
            required=True,
        )

    class Meta:
        description = (
            "Sets or clears the gift message and gift card type on an open checkout."
            + ADDED_IN_324
        )
        doc_category = DOC_CATEGORY_CHECKOUT
        error_type_class = CheckoutError
        error_type_field = "checkout_errors"
        webhook_events_info = [
            WebhookEventInfo(
                type=WebhookEventAsyncType.CHECKOUT_UPDATED,
                description="A checkout was updated.",
            )
        ]

    @classmethod
    def perform_mutation(  # type: ignore[override]
        cls,
        _root,
        info: ResolveInfo,
        /,
        *,
        id=None,
        input,
    ):
        checkout = cls.get_node_or_error(info, id, only_type=Checkout)
        if checkout.completing_started_at is not None:
            raise ValidationError(
                {
                    "id": ValidationError(
                        "Checkout is being completed.",
                        code=CheckoutErrorCode.INVALID.value,
                    )
                }
            )

        gift_message = input.get("gift_message")
        errors = {}
        if gift_message is not None:
            if len(gift_message) > GIFT_MESSAGE_MAX_LENGTH:
                errors["gift_message"] = ValidationError(
                    f"Gift message cannot exceed {GIFT_MESSAGE_MAX_LENGTH} characters.",
                    code=CheckoutErrorCode.INVALID.value,
                )
            elif "\n" in gift_message or "\r" in gift_message:
                errors["gift_message"] = ValidationError(
                    "Gift message cannot contain line breaks.",
                    code=CheckoutErrorCode.INVALID.value,
                )
        if errors:
            raise ValidationError(errors)

        update_fields = ["last_change"]
        if "gift_message" in input:
            checkout.gift_message = gift_message or ""
            update_fields.append("gift_message")
        if "gift_card_type" in input:
            checkout.gift_card_type = input["gift_card_type"] or ""
            update_fields.append("gift_card_type")
        checkout.save(update_fields=update_fields)

        manager = get_plugin_manager_promise(info.context).get()
        call_checkout_event(
            manager,
            event_name=WebhookEventAsyncType.CHECKOUT_UPDATED,
            checkout=checkout,
        )
        return CheckoutGiftMessageUpdate(
            checkout=SyncWebhookControlContext(node=checkout)
        )
