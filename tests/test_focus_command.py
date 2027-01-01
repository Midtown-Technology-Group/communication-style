from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from communication_style import main
from communication_style.models import CommunicationSample
from communication_style.storage import write_jsonl


@pytest.mark.parametrize(
    "flags, mail, members",
    [
        (["--no-refresh-mail"], False, False),
        ([], True, False),
        (["--no-refresh-mail", "--fetch-chat-members"], False, True),
        (["--fetch-chat-members"], True, True),
    ],
)
def test_focus_only_opens_graph_for_requested_enrichment(
    tmp_path, monkeypatch, flags, mail, members
):
    corpus, output = tmp_path / "samples.jsonl", tmp_path / "reports"
    sample = CommunicationSample("teams-chat", "one", None, "chat", "Topic", "Example")
    write_jsonl(corpus, [sample])
    build = Mock()
    build.return_value.sent_mail.return_value = []
    build.return_value.chat_members.return_value = []
    monkeypatch.setattr(main, "build_repository", build)

    result = CliRunner().invoke(
        main.app, ["focus", "--corpus", str(corpus), "-o", str(output), *flags]
    )
    assert result.exit_code == 0, result.output
    assert (output / "README.md").is_file()
    assert build.call_count == int(mail or members)
    assert build.return_value.sent_mail.called is mail
    assert build.return_value.chat_members.called is members
