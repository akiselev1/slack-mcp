"""Message bodies must survive being rendered, wherever Slack stored them."""

import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import slack_mcp_server as sms


@pytest.fixture(autouse=True)
def _no_api():
    async def passthrough(text):
        return text

    with patch.object(sms, "get_user_handle", new_callable=AsyncMock) as handle, patch.object(
        sms, "replace_user_mentions", side_effect=passthrough
    ):
        handle.return_value = ""
        yield handle


ALERT = {
    "ts": "1796921611.075299",
    "text": "",
    "username": "enmaas-inference",
    "attachments": [
        {
            "title": "[FIRING:1] EnMaaSInferenceCoverageMissing (stage enmaas-gateway)",
            "text": "No valid outcome for rits/zai-org/glm-5-3 within 180 seconds.",
            "fallback": "[FIRING:1] EnMaaSInferenceCoverageMissing",
            "fields": [
                {"title": "model", "value": "rits/zai-org/glm-5-3", "short": True},
                {"title": "severity", "value": "info", "short": True},
            ],
        }
    ],
}


class TestMessageBody:
    @pytest.mark.asyncio
    async def test_alertmanager_attachments_become_the_body(self):
        result = await sms.filter_message_fields(dict(ALERT))
        assert "EnMaaSInferenceCoverageMissing" in result
        assert "No valid outcome" in result
        assert "model: rits/zai-org/glm-5-3" in result

    @pytest.mark.asyncio
    async def test_sender_falls_back_to_username(self):
        result = await sms.filter_message_fields(dict(ALERT))
        assert result.startswith("[1796921611.075299] @enmaas-inference:")

    @pytest.mark.asyncio
    async def test_blocks_only_message_is_read(self):
        message = {
            "ts": "1.000001",
            "user": "U1",
            "blocks": [
                {"type": "header", "text": {"type": "plain_text", "text": "Probe stopped"}},
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "The CronJob is suspended."},
                    "fields": [{"type": "mrkdwn", "text": "*status:* suspended"}],
                },
            ],
        }
        result = await sms.filter_message_fields(message)
        assert "Probe stopped" in result
        assert "The CronJob is suspended." in result
        assert "*status:* suspended" in result

    @pytest.mark.asyncio
    async def test_plain_text_is_unchanged(self):
        message = {"ts": "2.000002", "text": "hello there", "username": "bot"}
        result = await sms.filter_message_fields(message)
        assert result == "[2.000002] @bot: hello there"

    @pytest.mark.asyncio
    async def test_attachment_text_matching_top_level_text_is_not_duplicated(self):
        message = {
            "ts": "3.000003",
            "user": "U1",
            "text": "same body",
            "attachments": [{"text": "same body"}],
        }
        result = await sms.filter_message_fields(message)
        assert result.count("same body") == 1
