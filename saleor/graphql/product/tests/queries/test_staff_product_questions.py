import graphene
import pytest

from .....product import models
from ....tests.utils import get_graphql_content

QUERY_STAFF_PRODUCT_QUESTIONS = """
    query StaffProductQuestions($status: ProductQuestionStatus) {
        staffProductQuestions(first: 10, status: $status) {
            totalCount
            edges {
                node {
                    text
                    status
                    createdAt
                    product {
                        id
                    }
                    asker {
                        email
                    }
                }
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


@pytest.fixture
def staff_questions_setup(product, product_with_images, customer_user):
    oldest = _create_question(
        product, customer_user, "Oldest?", models.ProductQuestion.STATUS_WAITING
    )
    middle = _create_question(
        product_with_images,
        customer_user,
        "Middle?",
        models.ProductQuestion.STATUS_PUBLISHED,
    )
    newest = _create_question(
        product, customer_user, "Newest?", models.ProductQuestion.STATUS_HIDDEN
    )
    return oldest, middle, newest


def test_staff_product_questions_lists_all_products_newest_first(
    staff_api_client,
    permission_manage_products,
    product,
    product_with_images,
    staff_questions_setup,
):
    # given
    staff_api_client.user.user_permissions.add(permission_manage_products)

    # when
    response = staff_api_client.post_graphql(QUERY_STAFF_PRODUCT_QUESTIONS)

    # then
    content = get_graphql_content(response)
    connection = content["data"]["staffProductQuestions"]
    assert connection["totalCount"] == 3
    edges = connection["edges"]
    assert [edge["node"]["text"] for edge in edges] == [
        "Newest?",
        "Middle?",
        "Oldest?",
    ]
    assert edges[0]["node"]["product"]["id"] == graphene.Node.to_global_id(
        "Product", product.pk
    )
    assert edges[1]["node"]["product"]["id"] == graphene.Node.to_global_id(
        "Product", product_with_images.pk
    )
    assert edges[0]["node"]["createdAt"]
    assert edges[0]["node"]["asker"]["email"]


def test_staff_product_questions_paginates_newest_first(
    staff_api_client,
    permission_manage_products,
    staff_questions_setup,
):
    # given
    staff_api_client.user.user_permissions.add(permission_manage_products)
    query = """
        query {
            staffProductQuestions(first: 2) {
                pageInfo { hasNextPage endCursor }
                edges { node { text } }
            }
        }
    """
    first_page = get_graphql_content(staff_api_client.post_graphql(query))["data"][
        "staffProductQuestions"
    ]
    cursor = first_page["pageInfo"]["endCursor"]
    second_query = """
        query($after: String) {
            staffProductQuestions(first: 2, after: $after) {
                pageInfo { hasNextPage }
                edges { node { text } }
            }
        }
    """

    # when
    response = staff_api_client.post_graphql(second_query, {"after": cursor})

    # then
    assert [edge["node"]["text"] for edge in first_page["edges"]] == [
        "Newest?",
        "Middle?",
    ]
    assert first_page["pageInfo"]["hasNextPage"] is True
    second_page = get_graphql_content(response)["data"]["staffProductQuestions"]
    assert [edge["node"]["text"] for edge in second_page["edges"]] == ["Oldest?"]
    assert second_page["pageInfo"]["hasNextPage"] is False


def test_staff_product_questions_filters_by_status(
    staff_api_client, permission_manage_products, staff_questions_setup
):
    # given
    staff_api_client.user.user_permissions.add(permission_manage_products)

    # when
    response = staff_api_client.post_graphql(
        QUERY_STAFF_PRODUCT_QUESTIONS, {"status": "WAITING"}
    )

    # then
    content = get_graphql_content(response)
    connection = content["data"]["staffProductQuestions"]
    assert connection["totalCount"] == 1
    assert [edge["node"]["text"] for edge in connection["edges"]] == ["Oldest?"]
    assert connection["edges"][0]["node"]["status"] == "WAITING"


def test_staff_product_questions_without_status_returns_every_status(
    staff_api_client, permission_manage_products, staff_questions_setup
):
    # given
    staff_api_client.user.user_permissions.add(permission_manage_products)

    # when
    response = staff_api_client.post_graphql(QUERY_STAFF_PRODUCT_QUESTIONS)

    # then
    content = get_graphql_content(response)
    statuses = {
        edge["node"]["status"]
        for edge in content["data"]["staffProductQuestions"]["edges"]
    }
    assert statuses == {"WAITING", "PUBLISHED", "HIDDEN"}


def test_staff_product_questions_rejects_staff_without_permission(
    staff_api_client, staff_questions_setup
):
    # when
    response = staff_api_client.post_graphql(QUERY_STAFF_PRODUCT_QUESTIONS)

    # then
    content = get_graphql_content(response, ignore_errors=True)
    assert content["errors"][0]["extensions"]["exception"]["code"] == (
        "PermissionDenied"
    )
    assert content["data"]["staffProductQuestions"] is None


def test_staff_product_questions_rejects_anonymous(api_client, staff_questions_setup):
    # when
    response = api_client.post_graphql(QUERY_STAFF_PRODUCT_QUESTIONS)

    # then
    content = get_graphql_content(response, ignore_errors=True)
    assert content["errors"][0]["extensions"]["exception"]["code"] == (
        "PermissionDenied"
    )
    assert content["data"]["staffProductQuestions"] is None


def test_staff_product_questions_paginates_last_newest_first(
    staff_api_client,
    permission_manage_products,
    staff_questions_setup,
):
    # given
    staff_api_client.user.user_permissions.add(permission_manage_products)
    query = """
        query {
            staffProductQuestions(last: 2) {
                pageInfo { hasPreviousPage hasNextPage }
                edges { node { text } }
            }
        }
    """

    # when
    response = staff_api_client.post_graphql(query)

    # then
    connection = get_graphql_content(response)["data"]["staffProductQuestions"]
    assert [edge["node"]["text"] for edge in connection["edges"]] == [
        "Middle?",
        "Oldest?",
    ]
    assert connection["pageInfo"]["hasPreviousPage"] is True
    assert connection["pageInfo"]["hasNextPage"] is False
