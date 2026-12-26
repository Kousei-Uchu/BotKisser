(() => {
  const $ = (id) => document.getElementById(id);
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  let data = null;
  let ladder = [];

  const el = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  };
  async function api(path, options = {}) {
    const response = await fetch(path, { ...options, headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf } });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.error || `Request failed (${response.status})`);
    return body;
  }
  const load = () => api(`/api/discord-permissions?guild_id=${encodeURIComponent($("guild-select").value)}`);
  const roleName = (id) => `@${data.roles.find((r) => r.id === id)?.name || id}`;

  function commandRow(command) {
    const fallback = command.default === null ? "everyone" : command.default === 0 ? "admins" : "staff permission";
    const options = [["default", `Default (${fallback})`], ["everyone", "Everyone"],
      ...[...data.ladder].reverse().map((id) => [id, `${roleName(id)} or above`]), ["admins", "Administrators only"]];
    if (command.level === "custom") options.unshift(["custom", "Custom (set in Discord)"]);
    const choice = el("select", { className: "filter-select", disabled: !data.connected, ariaLabel: `Who can use /${command.name}` },
      ...options.map(([value, textContent]) => el("option", { value, textContent })));
    choice.value = command.level;
    const status = el("span", { className: "form-feedback" });
    choice.onchange = async () => {
      choice.disabled = true;
      status.textContent = "Saving…";
      try {
        await api(`/api/discord-permissions/${command.id}`, { method: "PUT", body: JSON.stringify({ guild_id: data.guild_id, level: choice.value }) });
        command.level = choice.value;
        status.textContent = "Saved";
      } catch (error) {
        choice.value = command.level;
        status.textContent = error.message;
      }
      choice.disabled = false;
    };
    return el("div", { className: "permission-command" }, el("strong", { textContent: `/${command.name}` }), status, choice);
  }

  function render() {
    const query = $("discord-perm-search").value.trim().toLowerCase();
    $("discord-perm-list").replaceChildren(...data.commands.filter((c) => c.name.includes(query)).map(commandRow));
  }

  window.loadDiscordPermissions = async () => {
    const status = $("discord-perm-status");
    status.textContent = "Loading from Discord…";
    $("discord-perm-list").replaceChildren();
    try {
      data = await load();
      $("discord-connect").hidden = !data.configured;
      $("discord-connect").textContent = data.connected ? "Reconnect Discord" : "Connect Discord";
      const notes = [];
      if (!data.configured) notes.push("To edit, set DISCORD_CLIENT_SECRET in the bot's .env.");
      else if (!data.connected) notes.push(`Connect Discord to save changes. Redirect address: ${data.redirect_uri}`);
      if (!data.ladder.length) notes.push("Set up the Role hierarchy tab to get “or above” choices.");
      if (data.app_wide) notes.push("Integrations has app-wide overrides, which apply to commands left on Default.");
      status.textContent = notes.join(" ");
      render();
    } catch (error) {
      status.textContent = error.message;
    }
  };

  function drawLadder() {
    const button = (textContent, disabled, action) => {
      const node = el("button", { type: "button", className: "button secondary", textContent, disabled });
      node.onclick = () => { action(); drawLadder(); };
      return node;
    };
    const move = (from, to) => ladder.splice(to, 0, ...ladder.splice(from, 1));
    $("ladder-list").replaceChildren(...ladder.map((id, i) => el("li", { className: "ladder-row" },
      el("span", { textContent: roleName(id) }),
      button("↑", i === 0, () => move(i, i - 1)),
      button("↓", i === ladder.length - 1, () => move(i, i + 1)),
      button("Remove", false, () => ladder.splice(i, 1)))));
    $("ladder-add").replaceChildren(el("option", { value: "", textContent: "Add a role…" }),
      ...data.roles.filter((r) => !ladder.includes(r.id)).map((r) => el("option", { value: r.id, textContent: `@${r.name}` })));
  }

  window.loadRoleHierarchy = async () => {
    const status = $("ladder-status");
    status.textContent = "Loading from Discord…";
    $("ladder-save").disabled = true;
    try {
      data = await load();
      ladder = [...data.ladder];
      drawLadder();
      status.textContent = "";
      $("ladder-save").disabled = false;
    } catch (error) {
      status.textContent = error.message;
    }
  };

  $("discord-perm-search").addEventListener("input", () => data && render());
  $("ladder-add").addEventListener("change", (event) => {
    const id = event.target.value;
    if (!id) return;
    const order = data.roles.map((r) => r.id);
    const at = ladder.findIndex((other) => order.indexOf(other) > order.indexOf(id));
    ladder.splice(at < 0 ? ladder.length : at, 0, id);
    drawLadder();
  });
  $("ladder-save").addEventListener("click", async () => {
    const status = $("ladder-status");
    $("ladder-save").disabled = true;
    status.textContent = "Saving…";
    try {
      const result = await api("/api/role-hierarchy", { method: "PUT", body: JSON.stringify({ guild_id: data.guild_id, ladder }) });
      data.ladder = [...ladder];
      status.textContent = result.failed.length
        ? `Saved, but these need choosing again: ${result.failed.join(", ")}`
        : `Saved. ${result.updated} command(s) updated.`;
    } catch (error) {
      status.textContent = error.message;
    }
    $("ladder-save").disabled = false;
  });
})();
