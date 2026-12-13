function configPluginCircuit(dtoString) {
    const dto = JSON.parse(dtoString || "{}");
    const container = document.getElementById("configform_div");
    const client = LeTToPluginClient;
    const field = client.configField();
    if (!container || !field) return;

    const {button, empty, kinds, node, openEditor, read, root, symbolPreview} = LeTToCircuit;
    const parse = client.parseJsonValue;
    const fromField = parse(field.value);
    const original = fromField?.version ? fromField : parse(dto.config || dto.params?.config) || {};
    const availableKinds = Object.keys(kinds);
    const allowed = new Set(original.public?.allowed || availableKinds);
    const diagrams = {
        starter: read(original.public?.starter) || empty(),
        solution: read(original.solution) || empty(),
    };
    const relative = original.rules?.relative_tolerance ?? 0.05;
    const absolute = original.rules?.absolute_tolerance ?? 0;
    const weights = original.rules?.weights || {};
    const service = client.serviceBase("/plugincircuit", dto.serviceBase, dto.params?.serviceBase,
        dto.pluginDto?.params?.serviceBase);

    const section = root(container);
    section.classList.add("circuit-config");
    window.PluginConfigTheme?.apply(section);
    const main = node("div");
    const help = node("details", {className: "config-help circuit-config-help", open: true});
    const tips = node("ul");
    for (const tip of [
        "Zeichnen Sie die richtige Schaltung unter „Musterlösung“. Bauteiltypen aus der Musterlösung oder Startschaltung sind automatisch erlaubt. In der Liste können Sie weitere Typen für Lernende freigeben.",
        "Wählen Sie ein Symbol aus der Bauteilbibliothek rechts und klicken Sie ins Raster. Nach dem Klick auf den ersten Anschluss folgt eine gestrichelte Vorschau dem Mauszeiger. Klicken Sie auf den Zielanschluss, ins Raster für einen Knickpunkt oder auf eine Leitung für einen Abzweig.",
        "Neue Leitungen verlaufen rechtwinklig. Halten Sie beim Klick auf das Ziel Strg (auf dem Mac ⌘) gedrückt, um schräge Segmente zuzulassen.",
        "Wählen Sie ein Symbol aus. Strg+R dreht es um 90°, Strg+E spiegelt es. Auf dem Mac verwenden Sie ⌘.",
        "Die Gewichte bestimmen den Anteil an den Gesamtpunkten. Für Bauteilwerte gilt der größere Wert aus absoluter Toleranz (SI) und relativer Toleranz (% des Musterwerts).",
    ]) {
        tips.append(node("li", {textContent: tip}));
    }
    help.append(node("summary", {textContent: "Hilfe zum Konfigurationsdialog"}), tips, node("a", {
        href: service + "/help",
        target: "_blank",
        rel: "noopener noreferrer",
        textContent: "Ausführliche Circuit-Hilfe",
    }));

    const palette = node("fieldset");
    palette.append(node("legend", {textContent: "Erlaubte Bauteile"}));
    const choices = node("div", {className: "circuit-symbol-list"});
    palette.append(choices);
    const checkboxes = new Map();
    for (const [kind, {label, path}] of Object.entries(kinds)) {
        const option = node("input", {type: "checkbox", checked: allowed.has(kind)});
        const wrapper = node("label");
        wrapper.append(option, symbolPreview(path), label);
        choices.append(wrapper);
        checkboxes.set(kind, option);
        option.addEventListener("change", () => {
            if (option.disabled) return;
            if (option.checked) allowed.add(kind);
            else allowed.delete(kind);
            save();
            editors.starter.controller?.setAllowed([...allowed]);
        });
    }

    const rules = node("fieldset");
    rules.append(node("legend", {textContent: "Bewertung"}));
    const settings = node("div", {className: "circuit-fields"});
    rules.append(settings);
    function number(label, initial, max = 1e15, step = "any") {
        const input = node("input", {type: "number", value: initial, min: 0, max, step, required: true});
        const wrapper = node("label");
        wrapper.append(label, input);
        settings.append(wrapper);
        input.addEventListener("input", save);
        return input;
    }

    const relativeInput = number("Relative Toleranz (%)", relative * 100, 100);
    const absoluteInput = number("Absolute Toleranz (SI)", absolute);
    const partsInput = number("Gewicht Bauteile", weights.components ?? 2);
    const topologyInput = number("Gewicht Topologie", weights.topology ?? 5);
    const valuesInput = number("Gewicht Werte", weights.values ?? 3);
    const status = node("p", {className: "circuit-status"});
    status.setAttribute("role", "status");

    const panel = node("div", {className: "tab-panels circuit-editors"});
    const tabs = node("div", {className: "tab-buttons circuit-tabs"});
    const switchers = {
        starter: button("Startschaltung", () => showEditor("starter")),
        solution: button("Musterlösung", () => showEditor("solution")),
    };
    for (const control of Object.values(switchers)) {
        control.className = "tab-btn";
        tabs.append(control);
    }
    main.append(tabs, panel, palette, rules, status);
    section.append(main, help);

    const editors = {};
    for (const [key, diagram] of Object.entries(diagrams)) {
        const element = node("div");
        panel.append(element);
        const editor = editors[key] = {element};
        const editorKinds = key === "solution" ? availableKinds : [...allowed];
        openEditor(element, service, structuredClone(diagram), editorKinds, true, current => {
            diagrams[key] = current;
            save();
        }).then(controller => {
            if (key !== "starter") return;
            editor.controller = controller;
            controller?.setAllowed([...allowed]);
        });
    }

    function showEditor(key) {
        for (const [id, control] of Object.entries(switchers)) {
            const active = key === id;
            control.classList.toggle("active", active);
            control.setAttribute("aria-pressed", String(active));
            editors[id].element.hidden = !active;
        }
    }

    function syncRequiredKinds() {
        const starterKinds = new Set(diagrams.starter.topology.components.map(part => part.kind));
        const solutionKinds = new Set(diagrams.solution.topology.components.map(part => part.kind));
        const previousSize = allowed.size;
        for (const [kind, option] of checkboxes) {
            const reason = solutionKinds.has(kind) ? "Bauteiltyp wird in der Musterlösung verwendet."
                : starterKinds.has(kind) ? "Bauteiltyp wird in der Startschaltung verwendet." : "";
            if (reason) allowed.add(kind);
            option.checked = allowed.has(kind);
            option.disabled = Boolean(reason);
            option.parentElement.title = reason;
        }
        if (allowed.size !== previousSize) editors.starter.controller?.setAllowed([...allowed]);
    }

    function save() {
        syncRequiredKinds();
        const inputs = [relativeInput, absoluteInput, partsInput, topologyInput, valuesInput];
        if (inputs.some(input => !input.validity.valid)) {
            status.textContent = "Toleranzen und Gewichte müssen gültige Zahlen sein.";
            return;
        }
        const weights = {components: partsInput.valueAsNumber, topology: topologyInput.valueAsNumber,
            values: valuesInput.valueAsNumber};
        const config = {
            version: 1,
            public: {version: 1, allowed: [...allowed], starter: diagrams.starter},
            solution: diagrams.solution,
            rules: {relative_tolerance: relativeInput.valueAsNumber / 100,
                absolute_tolerance: absoluteInput.valueAsNumber, weights},
        };
        field.value = JSON.stringify(config);
        field.dispatchEvent(new Event("input", {bubbles: true}));
        const parts = [...diagrams.starter.topology.components, ...diagrams.solution.topology.components];
        if (parts.some(part => !allowed.has(part.kind))) {
            status.textContent = "Mindestens ein Bauteil liegt außerhalb der erlaubten Palette.";
        } else if (!diagrams.solution.topology.components.length) {
            status.textContent = "Legen Sie eine Musterlösung an.";
        } else if (!Object.values(weights).some(Boolean)) {
            status.textContent = "Vergeben Sie mindestens ein positives Gewicht.";
        } else if (weights.values && diagrams.solution.topology.components.some(part => kinds[part.kind]?.unit && part.value == null)) {
            status.textContent = "Mindestens ein Bauteilwert in der Musterlösung fehlt.";
        } else {
            status.textContent = "";
        }
    }

    showEditor("starter");
    save();
}
