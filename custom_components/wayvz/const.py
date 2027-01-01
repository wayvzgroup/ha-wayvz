"""Constants for the WAYVZ SMS integration."""

from __future__ import annotations

import re
from typing import Final

DOMAIN: Final = "wayvz"

API_BASE_URL: Final = "https://api.wayvzgroup.com"
SIGNUP_URL: Final = "https://api.wayvzgroup.com/signup"
DOCS_URL: Final = "https://api.wayvzgroup.com/docs"

CONF_SENDER: Final = "sender"
CONF_RECIPIENTS: Final = "recipients"

ATTR_SENDER: Final = "sender"

LIVE_KEY_PREFIX: Final = "sk_live_"
TEST_KEY_PREFIX: Final = "sk_test_"

# The API accepts up to 1,000 destinations per request and 1,600 characters
# of text (10 parts).
MAX_DESTINATIONS: Final = 1000
MAX_TEXT_LENGTH: Final = 1600

# Up to 11 letters or digits, or a number of up to 15 digits.
SENDER_PATTERN: Final = re.compile(r"^(?:[A-Za-z0-9]{1,11}|\+?[0-9]{1,15})$")

# International number written with +, 00 or as bare digits.
NUMBER_PATTERN: Final = re.compile(r"^(?:\+|00)?[0-9]{6,15}$")
NUMBER_STRIP_PATTERN: Final = re.compile(r"[\s\-().]")

# WhatsApp limits. A free-form text can be up to 4,096 characters. Template
# names are lowercase letters, digits and underscores; a language is a code
# such as en or pt_BR.
MAX_WHATSAPP_TEXT_LENGTH: Final = 4096
MAX_TEMPLATE_HEADER_TEXT_LENGTH: Final = 60
TEMPLATE_NAME_PATTERN: Final = re.compile(r"^[a-z0-9_]{1,512}$")
TEMPLATE_LANGUAGE_PATTERN: Final = re.compile(r"^[A-Za-z]{2,3}(?:_[A-Za-z0-9]{2,4})?$")
