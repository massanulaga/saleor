import graphene

from .....product import models
from ....tests.utils import get_graphql_content

QUERY_PRODUCT_QUESTIONS = """
    query ProductQuestions($productId: ID!) {
        productQuestions(productId: $productId) {
            id
            text
            answer
            status
            askerFirstName
        }
    }
"""

QUERY_PRODUCT_QUESTIONS_STAFF = """
    query ProductQuestions($productId: ID!) {
        productQuestions(productId: $productId) {
            status
            asker {
                email
            }
        }
    }
"""


def _create_question(product, asker, text, status):
    return models.ProductQuestion.objects.create(
        product=product,
        asker=asker,
        text=text,
        status=status,
        answer="An answer" if status != models.ProductQuestion.STATUS_WAITING else "",
    )


def test_product_questions_anonymous_sees_only_published(
    api_client, product, customer_user
):
    # given
    _create_question(
        product, customer_user, "Published?", models.ProductQuestion.STATUS_PUBLISHED
    )
    _create_question(
        product, customer_user, "Waiting?", models.ProductQuestion.STATUS_WAITING
    )
    _create_question(
        product, customer_user, "Hidden?", models.ProductQuestion.STATUS_HIDDEN
    )
    product_id = graphene.Node.to_global_id("Product", product.pk)

    # when
    response = api_client.post_graphql(
        QUERY_PRODUCT_QUESTIONS, {"productId": product_id}
    )

    # then
    content = get_graphql_content(response)
    questions = content["data"]["productQuestions"]
    assert [q["text"] for q in questions] == ["Published?"]
    assert questions[0]["status"] == "PUBLISHED"
    assert questions[0]["askerFirstName"] == customer_user.first_name


def test_product_questions_staff_with_permission_sees_all_statuses(
    staff_api_client,
    permission_manage_products,
    product,
    customer_user,
):
    # given
    staff_api_client.user.user_permissions.add(permission_manage_products)
    _create_question(
        product, customer_user, "Waiting?", models.ProductQuestion.STATUS_WAITING
    )
    _create_question(
        product, customer_user, "Hidden?", models.ProductQuestion.STATUS_HIDDEN
    )
    product_id = graphene.Node.to_global_id("Product", product.pk)

    # when
    response = staff_api_client.post_graphql(
        QUERY_PRODUCT_QUESTIONS_STAFF, {"productId": product_id}
    )

    # then
    content = get_graphql_content(response)
    questions = content["data"]["productQuestions"]
    assert sorted(q["status"] for q in questions) == ["HIDDEN", "WAITING"]
    assert all(q["asker"]["email"] == customer_user.email for q in questions)


def test_product_questions_staff_without_permission_sees_only_published(
    staff_api_client,
    product,
    customer_user,
):
    # given
    _create_question(
        product, customer_user, "Waiting?", models.ProductQuestion.STATUS_WAITING
    )
    _create_question(
        product, customer_user, "Published?", models.ProductQuestion.STATUS_PUBLISHED
    )
    product_id = graphene.Node.to_global_id("Product", product.pk)

    # when
    response = staff_api_client.post_graphql(
        QUERY_PRODUCT_QUESTIONS, {"productId": product_id}
    )

    # then
    content = get_graphql_content(response)
    questions = content["data"]["productQuestions"]
    assert [q["status"] for q in questions] == ["PUBLISHED"]


def test_product_questions_asker_first_name_null_when_empty(
    api_client, product, customer_user
):
    # given
    customer_user.first_name = ""
    customer_user.save(update_fields=["first_name"])
    _create_question(
        product, customer_user, "Published?", models.ProductQuestion.STATUS_PUBLISHED
    )
    product_id = graphene.Node.to_global_id("Product", product.pk)

    # when
    response = api_client.post_graphql(
        QUERY_PRODUCT_QUESTIONS, {"productId": product_id}
    )

    # then
    content = get_graphql_content(response)
    assert content["data"]["productQuestions"][0]["askerFirstName"] is None


QUERY_PRODUCT_QUESTION_PRODUCT = """
    query ProductQuestions($productId: ID!) {
        productQuestions(productId: $productId) {
            product {
                id
            }
        }
    }
"""


def test_product_questions_product_rejects_shopper(
    user_api_client, product, customer_user
):
    # given
    _create_question(
        product, customer_user, "Published?", models.ProductQuestion.STATUS_PUBLISHED
    )
    product_id = graphene.Node.to_global_id("Product", product.pk)

    # when
    response = user_api_client.post_graphql(
        QUERY_PRODUCT_QUESTION_PRODUCT, {"productId": product_id}
    )

    # then
    content = get_graphql_content(response, ignore_errors=True)
    assert content["errors"][0]["extensions"]["exception"]["code"] == (
        "PermissionDenied"
    )
    assert content["data"]["productQuestions"][0]["product"] is None


def test_product_questions_product_rejects_anonymous(
    api_client, product, customer_user
):
    # given
    _create_question(
        product, customer_user, "Published?", models.ProductQuestion.STATUS_PUBLISHED
    )
    product_id = graphene.Node.to_global_id("Product", product.pk)

    # when
    response = api_client.post_graphql(
        QUERY_PRODUCT_QUESTION_PRODUCT, {"productId": product_id}
    )

    # then
    content = get_graphql_content(response, ignore_errors=True)
    assert content["errors"][0]["extensions"]["exception"]["code"] == (
        "PermissionDenied"
    )
    assert content["data"]["productQuestions"][0]["product"] is None
