import graphene

from .....product import models
from ....tests.utils import assert_no_permission, get_graphql_content

MUTATION_QUESTION_ASK = """
    mutation QuestionAsk($productId: ID!, $text: String!) {
        questionAsk(productId: $productId, text: $text) {
            question {
                id
                text
                status
                askerFirstName
            }
            productErrors {
                field
                code
                message
            }
        }
    }
"""

MUTATION_QUESTION_ANSWER = """
    mutation QuestionAnswer($questionId: ID!, $answer: String!) {
        questionAnswer(questionId: $questionId, answer: $answer) {
            question {
                status
                answer
            }
            productErrors {
                code
            }
        }
    }
"""

MUTATION_QUESTION_PUBLISH = """
    mutation QuestionPublish($questionId: ID!) {
        questionPublish(questionId: $questionId) {
            question {
                status
            }
            productErrors {
                code
            }
        }
    }
"""

MUTATION_QUESTION_HIDE = """
    mutation QuestionHide($questionId: ID!) {
        questionHide(questionId: $questionId) {
            question {
                status
            }
            productErrors {
                code
            }
        }
    }
"""

MUTATION_QUESTION_UNHIDE = """
    mutation QuestionUnhide($questionId: ID!) {
        questionUnhide(questionId: $questionId) {
            question {
                status
            }
            productErrors {
                code
            }
        }
    }
"""


def _question(product, asker, status, answer=""):
    return models.ProductQuestion.objects.create(
        product=product,
        asker=asker,
        text="Is it waterproof?",
        status=status,
        answer=answer,
    )


def _question_id(question):
    return graphene.Node.to_global_id("ProductQuestion", question.pk)


def test_question_ask_rejects_anonymous(api_client, product):
    product_id = graphene.Node.to_global_id("Product", product.pk)

    response = api_client.post_graphql(
        MUTATION_QUESTION_ASK, {"productId": product_id, "text": "Hi?"}
    )

    assert_no_permission(response)
    assert not models.ProductQuestion.objects.exists()


def test_question_ask_creates_waiting_question(user_api_client, product, customer_user):
    product_id = graphene.Node.to_global_id("Product", product.pk)

    response = user_api_client.post_graphql(
        MUTATION_QUESTION_ASK,
        {"productId": product_id, "text": "  Is it waterproof?  "},
    )

    content = get_graphql_content(response)
    data = content["data"]["questionAsk"]
    assert data["productErrors"] == []
    assert data["question"]["status"] == "WAITING"
    assert data["question"]["text"] == "Is it waterproof?"
    assert data["question"]["askerFirstName"] == (customer_user.first_name or None)
    assert models.ProductQuestion.objects.get().asker == customer_user


def test_question_ask_rejects_empty_text(user_api_client, product):
    product_id = graphene.Node.to_global_id("Product", product.pk)

    response = user_api_client.post_graphql(
        MUTATION_QUESTION_ASK, {"productId": product_id, "text": "   "}
    )

    content = get_graphql_content(response)
    errors = content["data"]["questionAsk"]["productErrors"]
    assert [e["code"] for e in errors] == ["REQUIRED"]
    assert not models.ProductQuestion.objects.exists()


def test_question_ask_rejects_text_over_500_characters(user_api_client, product):
    product_id = graphene.Node.to_global_id("Product", product.pk)

    response = user_api_client.post_graphql(
        MUTATION_QUESTION_ASK, {"productId": product_id, "text": "a" * 501}
    )

    content = get_graphql_content(response)
    errors = content["data"]["questionAsk"]["productErrors"]
    assert [e["code"] for e in errors] == ["INVALID"]
    assert not models.ProductQuestion.objects.exists()


def test_question_ask_sixth_waiting_question_is_rejected(
    user_api_client, product, customer_user
):
    product_id = graphene.Node.to_global_id("Product", product.pk)
    for _ in range(5):
        _question(product, customer_user, models.ProductQuestion.STATUS_WAITING)

    response = user_api_client.post_graphql(
        MUTATION_QUESTION_ASK, {"productId": product_id, "text": "One more?"}
    )

    content = get_graphql_content(response)
    errors = content["data"]["questionAsk"]["productErrors"]
    assert [e["code"] for e in errors] == ["WAITING_QUESTIONS_LIMIT_REACHED"]
    assert models.ProductQuestion.objects.count() == 5


def test_question_ask_allowed_after_a_waiting_question_is_answered_and_published(
    user_api_client, product, customer_user
):
    product_id = graphene.Node.to_global_id("Product", product.pk)
    for _ in range(4):
        _question(product, customer_user, models.ProductQuestion.STATUS_WAITING)
    _question(
        product,
        customer_user,
        models.ProductQuestion.STATUS_PUBLISHED,
        answer="Yes.",
    )

    response = user_api_client.post_graphql(
        MUTATION_QUESTION_ASK, {"productId": product_id, "text": "Still allowed?"}
    )

    content = get_graphql_content(response)
    assert content["data"]["questionAsk"]["productErrors"] == []


def test_question_moderation_rejected_without_permission(
    staff_api_client, product, customer_user
):
    question = _question(product, customer_user, models.ProductQuestion.STATUS_WAITING)
    question_id = _question_id(question)

    for query, variables in [
        (MUTATION_QUESTION_ANSWER, {"questionId": question_id, "answer": "Yes"}),
        (MUTATION_QUESTION_PUBLISH, {"questionId": question_id}),
        (MUTATION_QUESTION_HIDE, {"questionId": question_id}),
        (MUTATION_QUESTION_UNHIDE, {"questionId": question_id}),
    ]:
        response = staff_api_client.post_graphql(query, variables)
        assert_no_permission(response)

    question.refresh_from_db()
    assert question.status == models.ProductQuestion.STATUS_WAITING
    assert question.answer == ""


def test_question_answer_and_publish_with_permission(
    staff_api_client, permission_manage_products, product, customer_user
):
    staff_api_client.user.user_permissions.add(permission_manage_products)
    question = _question(product, customer_user, models.ProductQuestion.STATUS_WAITING)
    question_id = _question_id(question)

    answer_response = staff_api_client.post_graphql(
        MUTATION_QUESTION_ANSWER, {"questionId": question_id, "answer": "Yes."}
    )
    answer_content = get_graphql_content(answer_response)
    assert answer_content["data"]["questionAnswer"]["question"]["answer"] == "Yes."
    assert answer_content["data"]["questionAnswer"]["question"]["status"] == "WAITING"

    publish_response = staff_api_client.post_graphql(
        MUTATION_QUESTION_PUBLISH, {"questionId": question_id}
    )
    publish_content = get_graphql_content(publish_response)
    assert publish_content["data"]["questionPublish"]["question"]["status"] == (
        "PUBLISHED"
    )
    question.refresh_from_db()
    assert question.answered_by == staff_api_client.user


def test_question_publish_requires_answer(
    staff_api_client, permission_manage_products, product, customer_user
):
    staff_api_client.user.user_permissions.add(permission_manage_products)
    question = _question(product, customer_user, models.ProductQuestion.STATUS_WAITING)

    response = staff_api_client.post_graphql(
        MUTATION_QUESTION_PUBLISH, {"questionId": _question_id(question)}
    )

    content = get_graphql_content(response)
    errors = content["data"]["questionPublish"]["productErrors"]
    assert [e["code"] for e in errors] == ["INVALID"]
    question.refresh_from_db()
    assert question.status == models.ProductQuestion.STATUS_WAITING


def test_question_hide_and_unhide_restores_status_from_answer(
    staff_api_client, permission_manage_products, product, customer_user
):
    staff_api_client.user.user_permissions.add(permission_manage_products)
    answered = _question(
        product,
        customer_user,
        models.ProductQuestion.STATUS_PUBLISHED,
        answer="Yes.",
    )
    unanswered = _question(
        product, customer_user, models.ProductQuestion.STATUS_WAITING
    )

    for question, expected in [(answered, "PUBLISHED"), (unanswered, "WAITING")]:
        hide_content = get_graphql_content(
            staff_api_client.post_graphql(
                MUTATION_QUESTION_HIDE, {"questionId": _question_id(question)}
            )
        )
        assert hide_content["data"]["questionHide"]["question"]["status"] == "HIDDEN"

        unhide_content = get_graphql_content(
            staff_api_client.post_graphql(
                MUTATION_QUESTION_UNHIDE, {"questionId": _question_id(question)}
            )
        )
        assert unhide_content["data"]["questionUnhide"]["question"]["status"] == (
            expected
        )
