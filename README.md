# WAYVZ SMS for Home Assistant

Send SMS from Home Assistant through [WAYVZ](https://api.wayvzgroup.com), a global SMS API with direct carrier routes.

The integration adds:

- an **SMS notify entity** that texts a fixed list of numbers, for use with the `notify.send_message` action;
- a **`wayvz.send_sms` action** that sends to any numbers you name, with an optional sender per message;
- **`wayvz.send_whatsapp_template`** and **`wayvz.send_whatsapp_text`** actions that send WhatsApp messages with the same API key.

## Before you start

1. Create a WAYVZ account at [api.wayvzgroup.com/signup](https://api.wayvzgroup.com/signup?ref=home-assistant).
2. Copy an API key from your account.
   - Keys starting with `sk_test_` are free sandbox keys. Messages are accepted and tracked, but nothing is delivered and nothing is charged. Use one to try the integration.
   - Keys starting with `sk_live_` send real messages and are charged at the [listed prices](https://api.wayvzgroup.com/pricing).
3. Decide on a sender: up to 11 letters or digits (for example `MyBrand`), or a number of up to 15 digits. Some countries require a registered sender; see the [API docs](https://api.wayvzgroup.com/docs).

## Install with HACS

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=wayvzgroup&repository=ha-wayvz&category=integration)

1. In Home Assistant, open **HACS**.
2. Open the menu in the top right corner and choose **Custom repositories**.
3. Add `https://github.com/wayvzgroup/ha-wayvz` with the type **Integration**.
4. Find **WAYVZ SMS** in HACS, select **Download**, and restart Home Assistant.

## Install by hand

Copy the `custom_components/wayvz` folder into the `custom_components` folder of your Home Assistant configuration directory, then restart Home Assistant.

## Set up

1. Go to **Settings > Devices & services > Add integration** and search for **WAYVZ SMS**.
2. Paste your API key and enter the default sender.
3. The key is checked with a read-only request that sends nothing and costs nothing.

To use the notify entity, open the integration, select **Configure**, and add the numbers that should receive its messages. You can change the default sender there too.

## Usage

### Text a fixed list of numbers (notify entity)

```yaml
action: notify.send_message
target:
  entity_id: notify.wayvz_sms_sms
data:
  title: Home alert
  message: The front door was opened.
```

The title, when given, is sent as the first line of the text. Check the entity ID on the integration page, as it depends on the account name.

### Text any number (`wayvz.send_sms`)

```yaml
action: wayvz.send_sms
data:
  target:
    - "+971501234567"
    - "+27821234567"
  message: The washing machine has finished.
```

With your own sender for this message:

```yaml
action: wayvz.send_sms
data:
  target: "+971501234567"
  sender: MyHome
  message: "Temperature in the server room is {{ states('sensor.server_room_temperature') }} C."
```

If more than one WAYVZ account is set up, add `config_entry_id` to choose which one sends.

The action can return the result, which includes the WAYVZ message ID and the status of each number:

```yaml
action: wayvz.send_sms
data:
  target: "+971501234567"
  message: Test message
response_variable: sms_result
```

### Example automation

```yaml
automation:
  - alias: Text me when the alarm goes off
    triggers:
      - trigger: state
        entity_id: alarm_control_panel.home
        to: triggered
    actions:
      - action: wayvz.send_sms
        data:
          target: "+971501234567"
          message: The home alarm was triggered at {{ now().strftime('%H:%M') }}.
```

## WhatsApp

WhatsApp uses the same API key as SMS. Your WAYVZ account needs a connected WhatsApp business number and approved message templates. Set these up in your WAYVZ account first. The SMS default sender is not used for WhatsApp: leave `sender` empty to send from your account's default WhatsApp number, or give the business number to send from.

### Send an approved template (`wayvz.send_whatsapp_template`)

Templates can reach anyone who has agreed to hear from you, at any time.

```yaml
action: wayvz.send_whatsapp_template
data:
  target: "+971501234567"
  template_name: order_update
  language: en
  body_values:
    - Sara
    - A-100
  button_values:
    - A-100
```

- `body_values` fill the template's body placeholders in order.
- `header_text` fills a text header, or `header_link` gives a public https link to the image, video or document for a media header. Use one or the other.
- `button_values` fill dynamic buttons in order, for example the end of a link or a coupon code.
- `language` is optional; without it the template's default language is used.

### Send a free-form text (`wayvz.send_whatsapp_text`)

```yaml
action: wayvz.send_whatsapp_text
data:
  target: "+971501234567"
  message: Your parcel has arrived at the front desk.
```

WhatsApp only delivers free-form text to people who wrote to your business in the last 24 hours. Other numbers are refused; send them a template instead.

Both actions accept `config_entry_id`, can return a result with `response_variable` like `wayvz.send_sms`, log a warning for each refused number, and fail only when every number is refused.

## Phone numbers

Write numbers in international format with `+`, `00` or as plain digits, for example `+971501234567`. Spaces, dashes and brackets are removed before sending. A message can go to up to 1,000 numbers at once and can be up to 1,600 characters long; long messages are sent as several parts and charged per part.

## Troubleshooting

- **The key is not accepted.** Check that it was copied in full and has not been revoked. If the key stops working later, Home Assistant asks you for a new one.
- **"Only accepts this live key from listed IP addresses".** Your account restricts live keys to an IP allowlist. Add your Home Assistant public IP address in your WAYVZ account.
- **A number is rejected.** The action logs a warning for each rejected number and fails only when every number is rejected. Rejected numbers are not charged.
- **Diagnostics.** Download diagnostics from the integration page. The API key and phone numbers are removed from the file.

## Changelog

### 1.1.0

- Added the `wayvz.send_whatsapp_template` and `wayvz.send_whatsapp_text` actions. SMS behaviour is unchanged.

## Support

Report problems at <https://github.com/wayvzgroup/ha-wayvz/issues>. API questions: <https://api.wayvzgroup.com/docs>.

## License

MIT. See [LICENSE](LICENSE).
