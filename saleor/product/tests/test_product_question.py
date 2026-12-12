from .. import models


def test_product_question_defaults(product, customer_user):
    question = models.ProductQuestion.objects.create(
        product=product, asker=customer_user, text="Is it waterproof?"
    )

    question.refresh_from_db()
    assert question.status == models.ProductQuestion.STATUS_WAITING
    assert question.answer == ""
    assert question.answered_by is None
    assert question.created_at is not None
    assert question.updated_at is not None


def test_deleting_product_deletes_its_questions(product, customer_user):
    models.ProductQuestion.objects.create(
        product=product, asker=customer_user, text="Is it waterproof?"
    )

    product.delete()

    assert not models.ProductQuestion.objects.exists()


def test_deleting_asker_deletes_their_questions(product, customer_user):
    models.ProductQuestion.objects.create(
        product=product, asker=customer_user, text="Is it waterproof?"
    )

    customer_user.delete()

    assert not models.ProductQuestion.objects.exists()


def test_deleting_answering_user_keeps_question(product, customer_user, staff_user):
    question = models.ProductQuestion.objects.create(
        product=product,
        asker=customer_user,
        text="Is it waterproof?",
        status=models.ProductQuestion.STATUS_PUBLISHED,
        answer="Yes, up to 10 metres.",
        answered_by=staff_user,
    )

    staff_user.delete()

    question.refresh_from_db()
    assert question.answered_by is None
    assert question.answer == "Yes, up to 10 metres."
    assert question.status == models.ProductQuestion.STATUS_PUBLISHED


def test_product_question_index_on_product_status_created_at():
    index = next(
        index
        for index in models.ProductQuestion._meta.indexes
        if index.name == "productquestion_prod_stat_idx"
    )

    assert index.fields == ["product", "status", "created_at"]
