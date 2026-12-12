from typing import cast

import graphene
from django.core.exceptions import ValidationError
from django.db import transaction

from .....account.models import User
from .....permission.auth_filters import AuthorizationFilters
from .....permission.enums import ProductPermissions
from .....product import models
from .....product.error_codes import ProductErrorCode
from ....core import ResolveInfo
from ....core.descriptions import ADDED_IN_324
from ....core.doc_category import DOC_CATEGORY_PRODUCTS
from ....core.mutations import BaseMutation
from ....core.types import ProductError
from ...types import Product, ProductQuestion

QUESTION_TEXT_MAX_LENGTH = 500
WAITING_QUESTIONS_LIMIT = 5


class QuestionAsk(BaseMutation):
    question = graphene.Field(
        ProductQuestion, description="The question that was submitted."
    )

    class Arguments:
        product_id = graphene.ID(
            required=True, description="ID of the product the question is about."
        )
        text = graphene.String(
            required=True,
            description=f"The question text, 1 to {QUESTION_TEXT_MAX_LENGTH} characters.",
        )

    class Meta:
        description = (
            "Asks a question about a product as the authenticated shopper. "
            "A shopper can have at most 5 questions waiting for an answer at once; "
            f"the next one is rejected.{ADDED_IN_324}"
        )
        doc_category = DOC_CATEGORY_PRODUCTS
        error_type_class = ProductError
        error_type_field = "product_errors"
        permissions = (AuthorizationFilters.AUTHENTICATED_USER,)

    @classmethod
    def perform_mutation(  # type: ignore[override]
        cls, _root, info: ResolveInfo, /, *, product_id, text
    ):
        user = cast(User, info.context.user)
        product = cls.get_node_or_error(
            info, product_id, field="product_id", only_type=Product
        )
        text = text.strip()
        if not text:
            raise ValidationError(
                {
                    "text": ValidationError(
                        "The question text cannot be empty.",
                        code=ProductErrorCode.REQUIRED.value,
                    )
                }
            )
        if len(text) > QUESTION_TEXT_MAX_LENGTH:
            raise ValidationError(
                {
                    "text": ValidationError(
                        f"The question text cannot exceed {QUESTION_TEXT_MAX_LENGTH} "
                        "characters.",
                        code=ProductErrorCode.INVALID.value,
                    )
                }
            )
        with transaction.atomic():
            # Lock the asker's row so concurrent submissions cannot both pass the limit.
            User.objects.select_for_update().filter(pk=user.pk).first()
            waiting_count = models.ProductQuestion.objects.filter(
                asker=user, status=models.ProductQuestion.STATUS_WAITING
            ).count()
            if waiting_count >= WAITING_QUESTIONS_LIMIT:
                raise ValidationError(
                    {
                        "text": ValidationError(
                            "You already have 5 questions waiting for an answer.",
                            code=ProductErrorCode.WAITING_QUESTIONS_LIMIT_REACHED.value,
                        )
                    }
                )
            question = models.ProductQuestion.objects.create(
                product=product, asker=user, text=text
            )
        return cls(question=question)


def _get_question_or_error(
    mutation: type[BaseMutation], info: ResolveInfo, question_id
):
    return mutation.get_node_or_error(
        info,
        question_id,
        field="question_id",
        only_type=ProductQuestion,
        qs=models.ProductQuestion.objects.select_related("product"),
    )


def _invalid_transition(message: str) -> ValidationError:
    return ValidationError(
        {"status": ValidationError(message, code=ProductErrorCode.INVALID.value)}
    )


class QuestionAnswer(BaseMutation):
    question = graphene.Field(
        ProductQuestion, description="The question with its answer."
    )

    class Arguments:
        question_id = graphene.ID(
            required=True, description="ID of the question to answer."
        )
        answer = graphene.String(
            required=True, description="The answer text. Must not be empty."
        )

    class Meta:
        description = (
            "Sets the answer to a question. The answer is not shown to shoppers until "
            f"the question is published.{ADDED_IN_324}"
        )
        doc_category = DOC_CATEGORY_PRODUCTS
        error_type_class = ProductError
        error_type_field = "product_errors"
        permissions = (ProductPermissions.MANAGE_PRODUCTS,)

    @classmethod
    def perform_mutation(  # type: ignore[override]
        cls, _root, info: ResolveInfo, /, *, question_id, answer
    ):
        question = _get_question_or_error(cls, info, question_id)
        answer = answer.strip()
        if not answer:
            raise ValidationError(
                {
                    "answer": ValidationError(
                        "The answer cannot be empty.",
                        code=ProductErrorCode.REQUIRED.value,
                    )
                }
            )
        question.answer = answer
        question.answered_by = info.context.user
        question.save(update_fields=["answer", "answered_by", "updated_at"])
        return cls(question=question)


class QuestionPublish(BaseMutation):
    question = graphene.Field(ProductQuestion, description="The published question.")

    class Arguments:
        question_id = graphene.ID(
            required=True, description="ID of the question to publish."
        )

    class Meta:
        description = (
            "Publishes an answered question so shoppers can see it. Only a waiting "
            f"question with a non-empty answer can be published.{ADDED_IN_324}"
        )
        doc_category = DOC_CATEGORY_PRODUCTS
        error_type_class = ProductError
        error_type_field = "product_errors"
        permissions = (ProductPermissions.MANAGE_PRODUCTS,)

    @classmethod
    def perform_mutation(  # type: ignore[override]
        cls, _root, info: ResolveInfo, /, *, question_id
    ):
        question = _get_question_or_error(cls, info, question_id)
        if question.status != models.ProductQuestion.STATUS_WAITING:
            raise _invalid_transition("Only a waiting question can be published.")
        if not question.answer:
            raise _invalid_transition("A question needs an answer before publishing.")
        question.status = models.ProductQuestion.STATUS_PUBLISHED
        question.save(update_fields=["status", "updated_at"])
        return cls(question=question)


class QuestionHide(BaseMutation):
    question = graphene.Field(ProductQuestion, description="The hidden question.")

    class Arguments:
        question_id = graphene.ID(
            required=True, description="ID of the question to hide."
        )

    class Meta:
        description = (
            "Hides a waiting or published question from shoppers. "
            f"A hidden question can be restored with questionUnhide.{ADDED_IN_324}"
        )
        doc_category = DOC_CATEGORY_PRODUCTS
        error_type_class = ProductError
        error_type_field = "product_errors"
        permissions = (ProductPermissions.MANAGE_PRODUCTS,)

    @classmethod
    def perform_mutation(  # type: ignore[override]
        cls, _root, info: ResolveInfo, /, *, question_id
    ):
        question = _get_question_or_error(cls, info, question_id)
        if question.status == models.ProductQuestion.STATUS_HIDDEN:
            raise _invalid_transition("The question is already hidden.")
        question.status = models.ProductQuestion.STATUS_HIDDEN
        question.save(update_fields=["status", "updated_at"])
        return cls(question=question)


class QuestionUnhide(BaseMutation):
    question = graphene.Field(ProductQuestion, description="The restored question.")

    class Arguments:
        question_id = graphene.ID(
            required=True, description="ID of the question to unhide."
        )

    class Meta:
        description = (
            "Restores a hidden question. It becomes published when it has an answer "
            f"and waiting when it has none.{ADDED_IN_324}"
        )
        doc_category = DOC_CATEGORY_PRODUCTS
        error_type_class = ProductError
        error_type_field = "product_errors"
        permissions = (ProductPermissions.MANAGE_PRODUCTS,)

    @classmethod
    def perform_mutation(  # type: ignore[override]
        cls, _root, info: ResolveInfo, /, *, question_id
    ):
        question = _get_question_or_error(cls, info, question_id)
        if question.status != models.ProductQuestion.STATUS_HIDDEN:
            raise _invalid_transition("Only a hidden question can be unhidden.")
        question.status = (
            models.ProductQuestion.STATUS_PUBLISHED
            if question.answer
            else models.ProductQuestion.STATUS_WAITING
        )
        question.save(update_fields=["status", "updated_at"])
        return cls(question=question)
