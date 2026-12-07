import json

from tests.support import Workday, catalog, choice, confirm, give_back, order_data, publish, read_edition, receive


def run_case(*, return_b_first):
    with Workday() as day:
        with day.office() as office:
            office.ok("POST", "/sample", {})
            morning = publish(office, "morning")
            permit = office.ok("POST", "/orders", order_data("move-c", "east", "C", ["A", "R"]))
            if return_b_first:
                other = office.ok("POST", "/orders", order_data("move-b", "west", "B", ["A"]))
        with day.desk("east") as east:
            intake = receive(east, permit)
            assert intake["permit"] == permit
        if return_b_first:
            with day.desk("west") as west:
                receive(west, other)
                other_receipt = confirm(west, other, "A")
            with day.office() as office:
                give_back(office, other, other_receipt)
        with day.office() as office:
            current = catalog(office)
            request = {"book_id": "river", "request_id": "full-book"}
            status, waiting = office.request("POST", "/editions", request)
            assert (status, waiting.get("error")) == (409, "PENDING_RETURNS"), waiting
            assert waiting["pending_order_ids"] == [permit["order_id"]], waiting
        with day.desk("east") as east:
            dropped = east.request("POST", "/confirmations", choice(permit, "A"), discard_body=True)
            assert dropped == (200, None), dropped
        with day.desk("east") as east:
            receipt = confirm(east, permit, "A")
            assert receipt == day.saved_receipt("east", permit["order_id"])
            status, changed = east.request("POST", "/confirmations", choice(permit, "R"))
            assert (status, changed.get("error")) == (409, "CHOICE_CONFLICT"), changed
        with day.office() as office:
            returned = give_back(office, permit, receipt)
            assert give_back(office, permit, receipt) == returned
            complete = office.ok("POST", "/editions", request)
            assert read_edition(office, morning["edition_id"]) == morning

    actual = {
        "approved": permit["approved"],
        "issued_revision": permit["issued_revision"],
        "before_revision": current["revision"],
        "before_order": current["reading_order"],
        "confirmed_parent": receipt["parent_id"],
        "returned_revision": returned["revision"],
        "published_order": complete["reading_order"],
    }
    expected = {
        "approved": ["A", "R"],
        "issued_revision": 1,
        "before_revision": 2 if return_b_first else 1,
        "before_order": ["A", "B", "C"],
        "confirmed_parent": "A",
        "returned_revision": 3 if return_b_first else 2,
        "published_order": ["A", "B", "C"] if return_b_first else ["A", "C", "B"],
    }
    assert actual == expected, (actual, expected)
    return actual


if __name__ == "__main__":
    result = {"original_tree": run_case(return_b_first=False), "after_b_return": run_case(return_b_first=True)}
    print("OPENING_EXAMPLE " + json.dumps(result, sort_keys=True))
