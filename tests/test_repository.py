from communication_style.repository import CommunicationRepository


class SyntheticGraph:
    BASE_URL = "https://synthetic.invalid"

    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def _request_with_retry(self, method, url, *, params):
        self.calls.append((url, params))
        payload = self.pages[url]

        class Response:
            def json(self):
                return payload

        return Response()


def message(message_id, sender, text="Synthetic note."):
    return {
        "id": message_id,
        "from": {"user": {"id": sender}},
        "body": {"content": text},
    }


def test_chat_limit_counts_authored_nonempty_samples_across_pages_and_chats():
    base = SyntheticGraph.BASE_URL
    graph = SyntheticGraph(
        {
            f"{base}/me/chats": {"value": [{"id": "one"}, {"id": "two"}]},
            f"{base}/me/chats/one/messages": {
                "value": [message("other", "other"), message("empty", "self", "")],
                "@odata.nextLink": f"{base}/next",
            },
            f"{base}/next": {"value": [message("mine-one", "self")]},
            f"{base}/me/chats/two/messages": {
                "value": [
                    message("other-two", "other"),
                    message("mine-two", "self"),
                    message("over-limit", "self"),
                ],
                "@odata.nextLink": f"{base}/must-not-fetch",
            },
        }
    )

    samples = CommunicationRepository(graph).authored_chat_messages(
        user_id="self", message_limit=2
    )

    assert [sample.id for sample in samples] == ["mine-one", "mine-two"]
    assert len(graph.calls) == 4
    assert graph.calls[2][1] is None


def test_unlimited_chat_collection_keeps_only_authored_nonempty_messages():
    base = SyntheticGraph.BASE_URL
    graph = SyntheticGraph(
        {
            f"{base}/me/chats": {"value": [{"id": "one"}]},
            f"{base}/me/chats/one/messages": {
                "value": [message("other", "other"), message("mine", "self")],
            },
        }
    )
    samples = CommunicationRepository(graph).authored_chat_messages(
        user_id="self", message_limit=None
    )
    assert [sample.id for sample in samples] == ["mine"]


def test_mail_limit_at_page_end_reports_the_page_without_following_the_link():
    base = SyntheticGraph.BASE_URL
    mail = f"{base}/me/mailFolders/sentitems/messages"
    graph = SyntheticGraph(
        {
            mail: {
                "value": [message("first", "self")],
                "@odata.nextLink": f"{base}/next",
            },
            f"{base}/next": {"value": [message("extra", "self")]},
        }
    )
    repo = CommunicationRepository(graph)
    progress = []
    repo.progress = lambda *event: progress.append(event)

    assert [sample.id for sample in repo.sent_mail(limit=1)] == ["first"]
    assert progress == [("sent mail", 1, 1)]
    assert [url for url, _ in graph.calls] == [mail]


def test_chat_limit_does_not_skip_messages_or_request_more_chats():
    chats = f"{SyntheticGraph.BASE_URL}/me/chats"
    graph = SyntheticGraph(
        {
            chats: {"value": [{"id": "one"}], "@odata.nextLink": f"{chats}/more"},
            f"{chats}/more": {"value": []},
            f"{chats}/one/messages": {"value": [message("mine", "self")]},
        }
    )
    samples = CommunicationRepository(graph).authored_chat_messages(
        user_id="self", chat_limit=1
    )
    assert [sample.id for sample in samples] == ["mine"]
    assert [url for url, _ in graph.calls] == [chats, f"{chats}/one/messages"]


def test_zero_quotas_do_not_open_a_page():
    base = SyntheticGraph.BASE_URL
    graph = SyntheticGraph(
        {
            f"{base}/me/mailFolders/sentitems/messages": {"value": []},
            f"{base}/me/chats": {"value": []},
        }
    )
    repo = CommunicationRepository(graph)
    assert repo.sent_mail(limit=0) == []
    assert repo.authored_chat_messages(user_id="self", chat_limit=0) == []
    assert repo.authored_chat_messages(user_id="self", message_limit=0) == []
    assert graph.calls == []
