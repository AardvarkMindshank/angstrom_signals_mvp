"""Patches the website's beta form handler (send-beta-request.php), which lives only on the server.

Run by the "Website form handlers" job (website-forms.yml, mode "patch"): it downloads the handler, runs this, checks
the PHP and uploads the result, keeping a backup on the server. Each change is applied once (a marker comment shows
it is in), so running it again changes nothing.

1 Dec 2026, the competing-products question:
- reads "conflict" (No / Yes), "conflict_with" (which company and role) and "conflict_true" (the declaration tick),
  and refuses the form without them (and "Yes" without a company);
- saves it to beta_requests.conflict ("No", or "Yes: <company and role>"); when the database doesn't have that
  column yet (sql/2026-12-29_beta_conflict.sql not run), saves the request without it rather than losing it;
- accepts the two new tool ticks (trade journals; sentiment or on-chain tools);
- puts the answer in the request email, and a ⚠️ in the subject for "Yes";
- the subject says MarketNavi, not Angstrom.

    python .github/scripts/patch_forms.py <folder with send-beta-request.php>
"""
import sys
from pathlib import Path

MARK = "/* conflict-of-interest 2026-12-01 */"


def sub(text: str, old: str, new: str) -> str:
    if old not in text:
        raise SystemExit(f"Not found in the handler (it has changed since this patch was written): {old[:80]!r}")
    return text.replace(old, new, 1)


MARK2 = "/* heard-about-us 2026-12-01 */"
HEARD = ["A friend or someone I know", "A MarketNavi tester invited me", "YouTube or TikTok", "X (Twitter)",
         "Facebook or Instagram", "Telegram or Discord", "Reddit", "LinkedIn", "A search engine",
         "A beta or startup directory", "Other"]


MARK3 = "/* recipients 2026-12-01 */"


def patch(text: str) -> str:
    return patch_drew(patch_recipients(patch_heard(patch_conflict(text))))


def patch_drew(text: str) -> str:
    """1 Dec 2026 (Angus): the copy goes to drew@marketnavi.ai, not the old address."""
    return text.replace("const CC_OTHERS    = 'drew@angstromsignals.com';", "const CC_OTHERS    = 'drew@marketnavi.ai';")


def patch_recipients(text: str) -> str:
    """1 Dec 2026 (Angus): requests go to angus@marketnavi.ai, copied to Drew and info@marketnavi.ai."""
    if MARK3 in text:
        return text
    text = sub(text, "const TO_ADDRESS   = 'drew@angstromsignals.com';",
               f"{MARK3}\nconst TO_ADDRESS   = 'angus@marketnavi.ai';\nconst CC_OTHERS    = 'drew@angstromsignals.com';")
    text = sub(text, "    'Cc: ' . CC_ADDRESS,", "    'Cc: ' . CC_OTHERS . ', ' . CC_ADDRESS,")
    return text


def patch_heard(text: str) -> str:
    """1 Dec 2026: "How did you hear about MarketNavi?" (optional): saved to beta_requests.heard and put in the email."""
    if MARK2 in text:
        return text
    allowed = ", ".join("'" + h.replace("'", "\\'") + "'" for h in HEARD)
    text = sub(text, "$conflict_true = ($_POST['conflict_true'] ?? '') !== '';",
               "$conflict_true = ($_POST['conflict_true'] ?? '') !== '';\n"
               f"{MARK2}\n"
               "$heard = clean_line((string) ($_POST['heard'] ?? ''), 60);\n"
               f"if (!in_array($heard, [{allowed}], true)) {{\n    $heard = '';\n}}")
    text = sub(text, "        'conflict' => $conflict_saved,\n",
               "        'conflict' => $conflict_saved,\n        'heard' => $heard,\n")
    text = sub(text, "        unset($retry['conflict']);\n", "        unset($retry['conflict'], $retry['heard']);\n")
    text = sub(text, "      . 'Competing products: '",
               "      . 'Heard about us: ' . ($heard !== '' ? $heard : '(not said)') . \"\\n\"\n      . 'Competing products: '")
    return text


def patch_conflict(text: str) -> str:
    if MARK in text:
        return text
    text = sub(text, "$consent     = ($_POST['consent'] ?? '') !== '';",
               "$consent     = ($_POST['consent'] ?? '') !== '';\n"
               f"{MARK}\n"
               "$conflict      = clean_line((string) ($_POST['conflict'] ?? ''), 3);\n"
               "$conflict_with = clean_line((string) ($_POST['conflict_with'] ?? ''), 150);\n"
               "$conflict_true = ($_POST['conflict_true'] ?? '') !== '';")
    text = sub(text, "'X (Twitter)', 'Discord or Telegram groups', 'Spreadsheets'];",
               "'X (Twitter)', 'Discord or Telegram groups', 'Spreadsheets',\n"
               "                     'A trade journal (TraderSync, Tradervue, Edgewonk, TradeZella and so on)',\n"
               "                     'Sentiment or on-chain tools (LunarCrush, Santiment, Glassnode and so on)'];")
    text = sub(text, "if (!$consent) {",
               "if (!in_array($conflict, ['No', 'Yes'], true)) {\n"
               "    show_page(400, 'Please answer the competing-products question', 'Tell us whether you work for, advise or own part of a company making similar products.');\n"
               "}\n"
               "if ($conflict === 'Yes' && $conflict_with === '') {\n"
               "    show_page(400, 'Please name the company', 'Tell us which company, and your role. It does not rule you out.');\n"
               "}\n"
               "if (!$conflict_true) {\n"
               "    show_page(400, 'One more tick needed', 'Please tick the box to confirm your answer about competing products.');\n"
               "}\n"
               "$conflict_saved = $conflict === 'Yes' ? clean_line('Yes: ' . $conflict_with, 200) : 'No';\n"
               "if (!$consent) {")
    # Save the answer; without the column yet, save the request without it rather than lose it.
    text = sub(text, "        'request_ref' => $ref,\n    ], JSON_UNESCAPED_UNICODE);",
               "        'request_ref' => $ref,\n        'conflict' => $conflict_saved,\n    ], JSON_UNESCAPED_UNICODE);")
    text = sub(text, "    $saved = curl_getinfo($ch, CURLINFO_HTTP_CODE) === 201;\n    curl_close($ch);",
               "    $saved = curl_getinfo($ch, CURLINFO_HTTP_CODE) === 201;\n    curl_close($ch);\n"
               "    if (!$saved) {                       // the database may not have the conflict column yet\n"
               "        $retry = json_decode($row, true);\n"
               "        unset($retry['conflict']);\n"
               "        $ch = curl_init(rtrim(SUPABASE_URL, '/') . '/rest/v1/beta_requests');\n"
               "        curl_setopt_array($ch, [\n"
               "            CURLOPT_POST           => true,\n"
               "            CURLOPT_POSTFIELDS     => json_encode($retry, JSON_UNESCAPED_UNICODE),\n"
               "            CURLOPT_HTTPHEADER     => array_merge(beta_supabase_headers(), ['Prefer: return=minimal']),\n"
               "            CURLOPT_RETURNTRANSFER => true,\n"
               "            CURLOPT_TIMEOUT        => 8,\n"
               "        ]);\n"
               "        @curl_exec($ch);\n"
               "        $saved = curl_getinfo($ch, CURLINFO_HTTP_CODE) === 201;\n"
               "        curl_close($ch);\n"
               "    }")
    text = sub(text, "      . 'Other tools: ' . ($tools_other !== '' ? $tools_other : '(none)') . \"\\n\\n\"",
               "      . 'Other tools: ' . ($tools_other !== '' ? $tools_other : '(none)') . \"\\n\"\n"
               "      . 'Competing products: ' . ($conflict === 'Yes' ? 'YES, ' . $conflict_with . ' (read before approving)' : 'No') . \"\\n\\n\"")
    text = sub(text, "$subject = clean_line('[Angstrom beta request] ' . $name . ' (' . $markets . ')', 150);",
               "$subject = clean_line(($conflict === 'Yes' ? '⚠️ ' : '') . '[MarketNavi beta request] ' . $name . ' (' . $markets . ')', 150);")
    return text


if __name__ == "__main__":
    f = Path(sys.argv[1]) / "send-beta-request.php"
    before = f.read_text(encoding="utf-8")
    after = patch(before)
    f.write_text(after, encoding="utf-8")
    print("patched send-beta-request.php" if after != before else "send-beta-request.php already has the patch")
