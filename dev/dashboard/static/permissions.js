(() => {
  const $ = (id) => document.getElementById(id);
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  let data = null, resources = { roles: [], channels: [] };

  const el = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  };
  const select = (options, value) => {
    const node = el("select", { className: "filter-select" }, ...options.map(([v, t]) => el("option", { value: v, textContent: t })));
    if (value !== undefined && !options.some(([v]) => v === value)) node.append(el("option", { value, textContent: value }));
    if (value !== undefined) node.value = value;
    return node;
  };
  async function api(path, options = {}) {
    const response = await fetch(path, { ...options, headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf } });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.error || `Request failed (${response.status})`);
    return body;
  }
  const guildQuery = () => `guild_id=${encodeURIComponent($("guild-select").value)}`;

  function targets(kind) {
    const guild = data.guild_id;
    if (kind === "1") return [[guild, "@everyone"], ...resources.roles.map((r) => [r.id, `@${r.name}`])];
    return [[String(BigInt(guild) - 1n), "All channels"], ...resources.channels.map((c) => [c.id, `#${c.name}`])];
  }

  function overrideRow(item, list) {
    const row = el("div", { className: "permission-row" });
    const kind = select([["1", "Role"], ["2", "Member"], ["3", "Channel"]], String(item.type));
    const allow = select([["true", "Allow"], ["false", "Deny"]], String(item.permission));
    let target;
    const draw = (value) => {
      const next = kind.value === "2"
        ? el("input", { value: value || "", placeholder: "Member ID", inputMode: "numeric" })
        : select(targets(kind.value), value);
      next.dataset.field = "id";
      if (target) target.replaceWith(next);
      target = next;
    };
    kind.dataset.field = "type";
    allow.dataset.field = "permission";
    kind.onchange = () => draw();
    draw(item.id);
    const remove = el("button", { type: "button", className: "button secondary", textContent: "Remove" });
    remove.onclick = () => row.remove();
    row.append(kind, target, allow, remove);
    list.append(row);
  }

  function commandCard(command) {
    const list = el("div", { className: "permission-rows" });
    (command.overrides || []).forEach((item) => overrideRow(item, list));
    const fallback = command.default === null ? "Everyone by default" : command.default === 0 ? "Admins only by default" : "Staff only by default";
    const summary = el("summary", {}, el("strong", { textContent: `/${command.name}` }),
      el("span", { className: "muted", textContent: command.overrides?.length ? `${command.overrides.length} override(s)` : fallback }));
    const add = el("button", { type: "button", className: "button secondary", textContent: "+ Add override" });
    add.onclick = () => overrideRow({ type: 1, id: data.guild_id, permission: true }, list);
    const save = el("button", { type: "button", className: "button primary", textContent: "Save to Discord", disabled: !data.connected });
    const status = el("span", { className: "form-feedback" });
    save.onclick = async () => {
      const permissions = [...list.children].map((row) => {
        const value = (name) => row.querySelector(`[data-field="${name}"]`).value.trim();
        return { type: Number(value("type")), id: value("id"), permission: value("permission") === "true" };
      });
      save.disabled = true;
      status.textContent = "Saving…";
      try {
        await api(`/api/discord-permissions/${command.id}`, { method: "PUT", body: JSON.stringify({ guild_id: data.guild_id, permissions }) });
        command.overrides = permissions;
        status.textContent = "Saved.";
      } catch (error) {
        status.textContent = error.message;
      }
      save.disabled = false;
    };
    return el("details", { className: "permission-command" }, summary, list, el("div", { className: "permission-actions" }, add, save, status));
  }

  function render() {
    const query = $("discord-perm-search").value.trim().toLowerCase();
    $("discord-perm-list").replaceChildren(...data.commands.filter((c) => c.name.includes(query)).map(commandCard));
  }

  window.loadDiscordPermissions = async () => {
    const status = $("discord-perm-status");
    status.textContent = "Loading from Discord…";
    $("discord-perm-list").replaceChildren();
    try {
      data = await api(`/api/discord-permissions?${guildQuery()}`);
      resources = await api(`/api/resources?${guildQuery()}`);
      $("discord-connect").hidden = !data.configured;
      $("discord-connect").textContent = data.connected ? "Reconnect Discord" : "Connect Discord";
      const notes = [];
      if (!data.configured) notes.push("To edit, set DISCORD_CLIENT_SECRET in the bot's .env.");
      else if (!data.connected) notes.push(`Connect Discord to save changes. Redirect address: ${data.redirect_uri}`);
      if (data.app_wide.length) notes.push("This server has app-wide overrides in Integrations. They apply to every command without its own.");
      status.textContent = notes.join(" ");
      render();
    } catch (error) {
      status.textContent = error.message;
    }
  };
  $("discord-perm-search").addEventListener("input", () => data && render());
})();
