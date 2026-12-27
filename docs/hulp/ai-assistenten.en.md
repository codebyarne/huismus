# AI assistants

You can let an AI assistant, such as ChatGPT, Claude or Gemini, work with
your records. The assistant can then read what's in them, update things and,
if you approve, issue, mail and record payments. You work in the assistant's app. In Huismus
you only connect it.

## What an assistant can do

- **Read:** the overview (revenue this year, your limit for the small business scheme (KOR), what's open
  and what's overdue), and what waits for you, as under To do. Find and
  open invoices, credit notes and quotes, also as a PDF. Find customers,
  expenses per year, your categories, what's under Bank, the year overview
  and the VAT return of a quarter, month or year, with what isn't counted.
  Of your settings it only sees what it needs: whether the KOR is on, your
  default language, your payment terms and the next number. It doesn't see
  your address, KvK number, IBAN, passwords or keys, nor mail texts or the
  mail log.
- **Make drafts:** make and change a draft invoice or quote, copy an
  invoice or quote as a new draft, turn a quote into a draft invoice, and
  make a draft credit note for an issued invoice.
- **Customers:** add, change and archive a customer. You manage contact
  persons yourself in Huismus. An issued document keeps the details that
  were on it. It can fill in or clear a date of birth. It can't read it back
  from the customer: there it only sees whether there is one. If it opens the
  PDF of an invoice with the date on it, it does see it there.
- **Expenses and categories:** add or change an expense, with the amount
  you paid. A category that isn't there yet, it adds. An expense the
  assistant made or changed stays under To check until you say it's right.
  It can also add and rename categories.
- **Process receipts:** your assistant reads the receipts without an
  expense and makes an expense from each one, or attaches it to an expense
  that's already there. It doesn't see other attachments. Want Huismus to
  do this by itself, without you asking? See
  [Receipt reading](bonnetjes.en.md#receipt-reading).
- **Bank:** skip a line and put it back.
- **With your permission:** what can't be undone or goes outside. That is
  issuing an invoice or credit note, sending a quote, mailing a document,
  sending a reminder for an overdue invoice, recording a payment, answering
  a quote, deleting a draft, expense or category, "Edit anyway" and undoing
  it, and at the bank confirming a match, recording a line or undoing a
  booking. The assistant first gets a summary to show you, such as the
  customer, the amount and the number, or what's outstanding after a
  payment. A quote takes your terms and conditions along, if you set them up, and a link
  your customer uses to accept it. The summary names them, and the assistant can leave them out. Then the assistant's app asks for your permission, with a
  button only you can press. If you choose "always allow" there, the app
  stops asking. Huismus can't see that.

What the assistant reads goes to the company behind that assistant (OpenAI,
Google or Anthropic). Huismus itself doesn't become reachable from the
internet for this, unless you set up a tunnel yourself.

## The Claude app

If you use the Huismus app on a Mac or Windows computer, you connect the
Claude app with one button:

1. In Huismus, open **Settings → AI assistants** and choose **Connect to
   Claude**.
2. The Claude app opens and asks whether you want to install Huismus.
   Confirm it.
3. Ask Claude something about your records, for example: "Which invoices
   are still unpaid?"

If the Claude app isn't on your computer yet, Huismus says so. Download it
from [claude.ai/download](https://claude.ai/download), then choose
**Connect to Claude** again.

Claude can only reach Huismus while the Huismus window is open. If it's
closed, Claude says Huismus isn't open. If you choose **New key** or
**Disconnect**, the Claude app can't reach it anymore either. To connect
again, choose **Connect to Claude**.

If Huismus runs on a Raspberry Pi or in Docker, this button isn't there.
Use Claude Code instead, below.

## Connecting

1. In Huismus, open **Settings → AI assistants** and choose **Connect**
   under Address and key. Huismus makes a secret key and shows the address
   and the key. The key shows as dots. **Show** reveals it; **Copy** copies
   it without showing it.
2. Give the assistant the address and the key. How you do that is below,
   per assistant. The key goes along as `Authorization: Bearer <key>`.
3. As soon as the assistant has asked something, the page says
   **Connected**.

All assistants that use the address share one key. If you choose **New
key** or **Disconnect**, the old key stops working for everyone. The key
isn't part of a backup. If you restore a backup on another computer, you
connect again. There's more in
[Moving to a new computer](nieuwe-computer.en.md).

## Which address to use

The AI assistants page shows the address you have Huismus open at, with
`/mcp` after it. In the desktop app that's `http://127.0.0.1:8765/mcp`. If
port 8765 was taken when the app started, it uses another port, and the
page shows that one. An assistant can only reach the desktop app while its
window is open.

If Huismus runs in Docker, a program on the same computer uses
`http://127.0.0.1:<port>/mcp`, with the port you opened with
`docker run -p`. Add `127.0.0.1` to `ALLOWED_HOSTS` too, for example
`-e ALLOWED_HOSTS=huismus.local,127.0.0.1`. Otherwise Huismus refuses the
request.

## ChatGPT

ChatGPT can't reach an address on your own computer or Pi by itself. It can
through OpenAI's tunnel (Secure MCP Tunnel): a program from OpenAI that you
run next to Huismus. Huismus doesn't include it. You get it, with its
instructions, from OpenAI. Give the tunnel program the address and the key.
Whether and when ChatGPT asks for permission is up to OpenAI.

## Claude Code

```
claude mcp add --transport http huismus http://127.0.0.1:8765/mcp \
  --header "Authorization: Bearer <key>"
```

Claude Code asks for permission before it uses an action of Huismus, unless
you've allowed that action before.

## Gemini CLI

Put this in `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "huismus": {
      "httpUrl": "http://127.0.0.1:8765/mcp",
      "headers": { "Authorization": "Bearer <key>" }
    }
  }
}
```

The Gemini app can't work with custom connections in the Netherlands yet.
