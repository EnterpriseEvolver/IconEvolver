const form = document.querySelector("form");
const field = document.querySelector("#word");
const submit = document.querySelector("button");
const panel = document.querySelector("section");

function add(parent, tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
}

form.addEventListener("submit", async event => {
    event.preventDefault();
    const name = field.value.trim();
    if (!name) return;
    submit.disabled = true;
    field.readOnly = true;
    panel.textContent = "Checking federal records…";
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 10000);
    try {
        const response = await fetch(form.action, {
            method: "POST", headers: {"Content-Type": "application/json"},
            body: JSON.stringify(name), credentials: "omit", redirect: "error",
            cache: "no-store", signal: controller.signal
        });
        if (!response.ok) {
            panel.textContent = response.status === 429 ? "Search limit reached. Try again later or search USPTO."
                : "Check unavailable. Use the official search below.";
            return;
        }
        const {through, records, more} = await response.json();
        const old = Date.now() - Date.parse(through + "T00:00:00Z") >= 4 * 86400000;
        panel.replaceChildren();
        add(panel, "h2", records.length ? "Exact wording matches" :
            (old ? "Review current records at USPTO" : "No exact wording match in these files"));
        add(panel, "p", "Files through " + through + (old ? " · Updates overdue. Check the official database." : ""));
        if (more) add(panel, "p", "Only a selection is shown. Search USPTO for more results.");
        for (const [serial, code, txn, status] of records) {
            if (!/^[0-9]{8}$/.test(serial)) throw new Error();
            const row = add(panel, "article", "");
            add(row, "strong", status);
            const link = add(row, "a", "USPTO serial " + serial + " ↗");
            link.href = "https://tsdr.uspto.gov/#caseNumber=" + serial + "&caseSearchType=US_APPLICATION&caseType=DEFAULT&searchType=statusSearch";
            link.target = "_blank";
            link.rel = "noreferrer";
            add(row, "small", "Code " + code + " · Transaction " + txn.slice(0,4) + "-" + txn.slice(4,6) + "-" + txn.slice(6));
        }
    } catch {
        panel.textContent = "Check unavailable. Use the official search below.";
    } finally {
        clearTimeout(timer);
        field.readOnly = false;
        submit.disabled = false;
    }
});
field.addEventListener("input", () => panel.replaceChildren());
