const byId = id => document.getElementById(id);

function row(tag, cells) {
    const element = document.createElement(tag);
    const cellTag = tag === "tr" ? "td" : "span";
    for (const value of cells) {
        const cell = document.createElement(cellTag);
        cell.textContent = value;
        element.append(cell);
    }
    return element;
}

function drawChart(history) {
    const values = Array(60 - history.length).fill(0).concat(history);
    const peak = Math.max(1, ...values);
    const points = values.map((value, index) => {
        const x = index * 600 / 59;
        const y = 98 - value * 94 / peak;
        return x + "," + y;
    });
    byId("line").setAttribute("points", points.join(" "));
    byId("area").setAttribute("d", "M0 100 L" + points.join(" ") + " L600 100 Z");
}

function render(data) {
    const reads = data.hits + data.misses;
    byId("status").textContent = data.save_error ? "Autosave failed" : "● Connected";
    byId("count").textContent = data.count;
    byId("capacity").textContent = data.capacity.toLocaleString() + " key limit";
    byId("rate").textContent = reads ? Math.round(data.hits * 100 / reads) + "%" : "—";
    byId("reads").textContent = data.hits + (data.hits === 1 ? " hit · " : " hits · ")
        + data.misses + (data.misses === 1 ? " miss" : " misses");
    byId("clients").textContent = data.clients;
    byId("speed").textContent = data.history.at(-1) ?? 0;
    byId("total").textContent = data.total + " successful commands";
    drawChart(data.history);

    const keys = byId("keys");
    keys.replaceChildren();
    for (const [key, value, ttl] of data.keys) {
        keys.append(row("tr", [key, JSON.stringify(value), ttl < 0 ? "No expiry" : ttl + "s"]));
    }
    if (!data.count) {
        const empty = row("tr", ["No live keys. Try the presence demo."]);
        empty.firstChild.colSpan = 3;
        keys.append(empty);
    }

    const events = byId("events");
    events.replaceChildren();
    for (const [time, name, key, status] of data.events) {
        const event = row("div", [time, name + " " + key, status]);
        event.className = "event";
        events.append(event);
    }
    if (!data.events.length) {
        events.textContent = "Waiting for a command…";
    }
}

async function refresh() {
    try {
        const response = await fetch("/api/state");
        if (!response.ok) throw new Error("Unavailable");
        render(await response.json());
    } catch {
        byId("status").textContent = "Offline · last known data";
    }
}

async function execute(command) {
    const response = await fetch("/api/command", {
        method: "POST",
        headers: {"X-TinyCache": "console"},
        body: command
    });
    const data = await response.json();
    if (data.error) throw new Error(data.error);
    byId("result").textContent = "> " + command + "\n" + JSON.stringify(data.result);
    await refresh();
    return data.result;
}

byId("console").onsubmit = async event => {
    event.preventDefault();
    try {
        await execute(byId("command").value);
    } catch (error) {
        byId("result").textContent = error.message;
    }
};

for (const button of byId("samples").children) {
    button.onclick = () => {
        byId("command").value = button.textContent;
        byId("console").requestSubmit();
    };
}

byId("demo").onclick = async () => {
    const button = byId("demo");
    const notice = byId("notice");
    const key = "demo:online:" + Date.now();
    button.disabled = true;
    try {
        await execute("SETEX " + key + " 8 online");
        await execute("GET " + key);
        notice.textContent = "First GET found the user online. Watch the TTL count down from 8 seconds.";
        await new Promise(resolve => setTimeout(resolve, 9000));
        const result = await execute("GET " + key);
        notice.textContent = result === null
            ? "Second GET missed. The temporary key is gone. Compare the two reads in Activity."
            : "The key still exists. Check its TTL.";
    } catch (error) {
        notice.textContent = error.message;
    } finally {
        button.disabled = false;
    }
};

refresh();
setInterval(refresh, 1000);
