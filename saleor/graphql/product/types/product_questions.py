import graphene

from ....permission.enums import ProductPermissions
from ....product import models
from ...core import ResolveInfo
from ...core.connection import CountableConnection
from ...core.context import ChannelContext
from ...core.descriptions import ADDED_IN_324
from ...core.doc_category import DOC_CATEGORY_PRODUCTS
from ...core.fields import PermissionsField
from ...core.scalars import DateTime
from ...core.types import ModelObjectType
from ...core.utils import to_global_id_or_none


def _user_type():
    from ...account.types import User

    return User


def _product_type():
    from .products import Product

    return Product


class ProductQuestionStatus(graphene.Enum):
    WAITING = models.ProductQuestion.STATUS_WAITING
    PUBLISHED = models.ProductQuestion.STATUS_PUBLISHED
    HIDDEN = models.ProductQuestion.STATUS_HIDDEN


class ProductQuestion(ModelObjectType[models.ProductQuestion]):
    id = graphene.ID(required=True, description="The ID of the question.")
    text = graphene.String(required=True, description="The question text.")
    answer = graphene.String(
        required=True,
        description="The answer text. Empty until a staff member answers.",
    )
    status = graphene.Field(
        ProductQuestionStatus,
        required=True,
        description="The moderation status of the question.",
    )
    asker_first_name = graphene.String(
        description=(
            "The first name of the shopper who asked the question. Null when the "
            f"shopper has no first name.{ADDED_IN_324}"
        ),
    )
    asker = PermissionsField(
        lambda: _user_type(),
        description=(
            "The shopper who asked the question. Visible only to staff with "
            f"the manage products permission.{ADDED_IN_324}"
        ),
        permissions=[ProductPermissions.MANAGE_PRODUCTS],
    )
    created_at = DateTime(required=True, description="When the question was submitted.")
    product = PermissionsField(
        lambda: _product_type(),
        description=(
            "The product the question was asked about. Visible only to staff with "
            f"the manage products permission.{ADDED_IN_324}"
        ),
        permissions=[ProductPermissions.MANAGE_PRODUCTS],
    )

    class Meta:
        description = (
            "A question a shopper asked about a product, with the staff answer "
            f"once given.{ADDED_IN_324}"
        )
        doc_category = DOC_CATEGORY_PRODUCTS
        model = models.ProductQuestion

    @staticmethod
    def resolve_id(root: models.ProductQuestion, _info: ResolveInfo):
        return to_global_id_or_none(root)

    @staticmethod
    def resolve_answer(root: models.ProductQuestion, _info: ResolveInfo):
        return root.answer

    @staticmethod
    def resolve_asker_first_name(root: models.ProductQuestion, _info: ResolveInfo):
        return root.asker.first_name or None

    @staticmethod
    def resolve_asker(root: models.ProductQuestion, _info: ResolveInfo):
        return root.asker

    @staticmethod
    def resolve_product(root: models.ProductQuestion, _info: ResolveInfo):
        return ChannelContext(node=root.product, channel_slug=None)


class ProductQuestionCountableConnection(CountableConnection):
    class Meta:
        doc_category = DOC_CATEGORY_PRODUCTS
        node = ProductQuestion
        description = (
            f"Represents a connection to a list of product questions.{ADDED_IN_324}"
        )
