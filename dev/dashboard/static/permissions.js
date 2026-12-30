(() => {
  const $ = (id) => document.getElementById(id);
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  let data = null;
  let ladder = [];
  let saving = Promise.resolve();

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

  function rolePicker(selected, onChange, label) {
    const box = el("div", { className: "role-picker" });
    const draw = () => {
      const chips = selected.map((id) => {
        const chip = el("button", { type: "button", className: "role-chip", textContent: `${roleName(id)} ×`, disabled: !data.connected });
        chip.onclick = () => { selected.splice(selected.indexOf(id), 1); draw(); onChange(); };
        return chip;
      });
      const add = el("select", { className: "filter-select", ariaLabel: label, disabled: !data.connected },
        el("option", { value: "", textContent: "+ Add role" }),
        ...data.roles.filter((r) => !selected.includes(r.id)).map((r) => el("option", { value: r.id, textContent: `@${r.name}` })));
      add.onchange = () => { selected.push(add.value); draw(); onChange(); };
      box.replaceChildren(el("span", { className: "muted", textContent: label }), ...chips, add);
    };
    draw();
    return box;
  }

  async function syncRoles(status) {
    const send = (extra) => api("/api/role-permissions", { method: "POST", body: JSON.stringify({ guild_id: data.guild_id, ...extra }) });
    const { changes, notes } = await send({});
    if (!changes.length) return notes.join(" ");
    const lines = changes.map((c) => `${c.grant ? "Grant" : "REMOVE"} ${c.permission} ${c.grant ? "to" : "from"} ${c.role}`);
    if (!window.confirm(`Change these Discord role permissions?\n\n${lines.join("\n")}\n\n${notes.join("\n")}`)) return "Role permissions not changed.";
    status.textContent = "Updating roles…";
    const result = await send({ apply: changes });
    return result.failed.length ? `Some roles failed: ${result.failed.join(", ")}` : `${changes.length} role permission change(s) made.`;
  }

  function commandRow(command) {
    const [top] = data.ladder;
    const options = [...data.ladder].reverse().map((id) => [id, `${roleName(id)} or above${id === top ? " (default)" : ""}`]);
    options.push(["everyone", "Everyone"]);
    const choice = el("select", { className: "filter-select", disabled: !data.connected || !top, ariaLabel: `Who can use /${command.name}` },
      ...options.map(([value, textContent]) => el("option", { value, textContent })));
    choice.value = command.level || "";
    const status = el("span", { className: "form-feedback", textContent: command.error || (command.state === "differs" ? "Differs in Discord" : "") });
    const extras = [...command.extras];
    const link = el("input", { type: "checkbox", checked: command.linked, disabled: !data.connected });
    const save = () => {
      const wanted = { level: choice.value, extras: [...extras], linked: link.checked };
      const guild_id = data.guild_id;
      status.textContent = "Saving…";
      // One save after another, so a slow earlier request can't undo a later one
      saving = saving.then(async () => {
        try {
          await api(`/api/discord-permissions/${command.id}`, { method: "PUT", body: JSON.stringify({ guild_id, ...wanted }) });
          Object.assign(command, wanted, { state: "synced", error: "" });
          const note = wanted.linked && guild_id === data.guild_id ? await syncRoles(status) : "";
          status.textContent = note || "Saved";
        } catch (error) {
          command.error = `Not saved: ${error.message}`;
          render(); // put the controls back to what is really saved
        }
      });
    };
    choice.onchange = save;
    link.onchange = save;
    const more = [rolePicker(extras, save, "Also allow")];
    if (command.permission) {
      more.push(el("label", { className: "auto-refresh" }, link, el("span", { textContent: `Also manage the ${command.permission} role permission` })));
    }
    const subs = command.subcommands.map((name) => el("li", {}, el("code", { textContent: `/${name}` }),
      el("span", { className: "muted", textContent: `follows /${command.name}` })));
    return el("div", { className: "permission-command" }, el("strong", { textContent: `/${command.name}` }), status, choice,
      el("div", { className: "permission-extra" }, ...more),
      ...(subs.length ? [el("ul", { className: "permission-subcommands" }, ...subs)] : []));
  }

  function render() {
    const query = $("discord-perm-search").value.trim().toLowerCase();
    $("discord-perm-list").replaceChildren(...data.commands.filter((c) => [c.name, ...c.subcommands].some((n) => `/${n}`.includes(query))).map(commandRow));
  }

  window.loadDiscordPermissions = async () => {
    const status = $("discord-perm-status");
    status.textContent = "Loading from Discord…";
    $("discord-perm-list").replaceChildren();
    try {
      data = await load();
      let failed = [];
      if (data.connected && data.ladder.length && data.commands.some((c) => c.state === "pending")) {
        status.textContent = "Applying the default to new commands…";
        ({ failed } = await api("/api/discord-permissions/apply-defaults", { method: "POST", body: JSON.stringify({ guild_id: data.guild_id }) }));
        data = await load();
      }
      $("discord-connect").hidden = !data.configured;
      $("discord-connect").textContent = data.connected ? "Reconnect Discord" : "Connect Discord";
      const notes = [];
      if (!data.configured) notes.push("To edit, set DISCORD_CLIENT_SECRET in the bot's .env.");
      else if (!data.connected) notes.push(`Connect Discord to save changes. Redirect address: ${data.redirect_uri}`);
      if (!data.ladder.length) notes.push("Set up the Role hierarchy tab. Until then only administrators can use commands without overrides.");
      if (failed.length) notes.push(`Couldn't apply the default to: ${failed.join(", ")}`);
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
      const always = [...data.always];
      data.pendingAlways = always;
      drawLadder();
      $("always-list").replaceChildren(rolePicker(always, () => {}, "Always allowed"));
      $("export-link").href = `/api/permissions/export?guild_id=${encodeURIComponent(data.guild_id)}`;
      status.textContent = data.connected ? "" : "Connect Discord on the Commands page to make changes.";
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
      const result = await api("/api/role-hierarchy", { method: "PUT", body: JSON.stringify({ guild_id: data.guild_id, ladder, always: data.pendingAlways }) });
      data.ladder = [...ladder];
      status.textContent = result.failed.length
        ? `Saved, but these need choosing again: ${result.failed.join(", ")}`
        : `Saved. ${result.updated} command(s) updated.`;
      const note = await syncRoles(status);
      status.textContent = `${result.failed.length ? `Failed: ${result.failed.join(", ")}` : `Saved. ${result.updated} command(s) updated.`} ${note}`;
    } catch (error) {
      status.textContent = error.message;
    }
    $("ladder-save").disabled = false;
  });

  let pending = null;
  const importStatus = (text) => { $("import-status").textContent = text; };
  const resetImport = () => { pending = null; $("import-apply").disabled = true; $("import-plan").replaceChildren(); };
  document.querySelectorAll("#import-file, [data-import-section], #guild-select").forEach((node) => node.addEventListener("change", resetImport));
  $("import-preview").addEventListener("click", async () => {
    resetImport();
    try {
      const file = $("import-file").files[0];
      if (!file) throw new Error("Choose a .json file first.");
      const request = { guild_id: $("guild-select").value, document: JSON.parse(await file.text()),
        sections: [...document.querySelectorAll("[data-import-section]:checked")].map((n) => n.dataset.importSection) };
      const { plan, notes } = await api("/api/permissions/import", { method: "POST", body: JSON.stringify(request) });
      $("import-plan").replaceChildren(...[...plan, ...notes.map((n) => `Skipped: ${n}`)].map((t) => el("li", { textContent: t })));
      pending = { ...request, apply: plan };
      $("import-apply").disabled = !plan.length;
      importStatus(plan.length ? `${plan.length} change(s). Check them, then apply.` : "Nothing to change.");
    } catch (error) {
      importStatus(error.message);
    }
  });
  $("import-apply").addEventListener("click", async () => {
    if (!pending || !window.confirm("Apply the previewed changes?")) return;
    $("import-apply").disabled = true;
    importStatus("Applying…");
    try {
      const result = await api("/api/permissions/import", { method: "POST", body: JSON.stringify(pending) });
      await window.loadRoleHierarchy();
      const note = await syncRoles($("import-status"));
      importStatus(`${result.failed.length ? `Failed: ${result.failed.join(", ")}` : "Imported."} ${note}`);
    } catch (error) {
      importStatus(error.message);
    }
  });
})();
