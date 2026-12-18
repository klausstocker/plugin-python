function configPluginCircuit(dtoString) {
    const CIRCUIT_CONFIG_SCRIPT_COMMIT_HASH = "unknown";
    const dto = JSON.parse(dtoString || "{}");
    const container = document.getElementById("configform_div");
    const client = LeTToPluginClient;
    const field = client.configField();
    if (!container || !field) return;

    const {button, empty, kinds, node, numberInput, openEditor, read, readPublicConfig, root,
        serviceBase, statusLine, symbolPreview, componentLimit, inputOutputKind, syncInputOutputs} = LeTToCircuit;
    const parse = client.parseJsonValue;
    const fromField = parse(field.value);
    const original = fromField?.version ? fromField : parse(dto.config || dto.params?.config) || {};
    const {starter, allowed: allowedKinds} = readPublicConfig(original.public);
    const allowed = new Set(allowedKinds);
    const diagrams = {starter, solution: read(original.solution) || empty()};
    const relative = original.rules?.relative_tolerance ?? 0.05;
    const absolute = original.rules?.absolute_tolerance ?? 0;
    const weights = original.rules?.weights || {};
    const service = serviceBase(dto, dto.pluginDto?.params?.serviceBase);
    const helpUrl = circuitHelpUrl(service, dto.params?.serviceBase, dto.pluginDto?.params?.serviceBase);

    const section = root(container);
    section.classList.add("circuit-config");
    window.PluginConfigTheme?.apply(section);
    const main = node("div");
    const help = node("details", {className: "config-help circuit-config-help", open: true});
    const tips = node("ul");
    for (const tip of [
        "Zeichnen Sie die richtige Schaltung unter „Musterlösung“. Bauteiltypen aus der Musterlösung oder Startschaltung sind automatisch erlaubt. Unter „Configuration“ können Sie weitere Typen für Lernende freigeben.",
        "Platzieren Sie Input/Output in der Musterlösung. Die Anschlüsse werden automatisch in die Startschaltung übernommen und können nur in der Musterlösung entfernt werden.",
        "Wählen Sie ein Symbol aus der Bauteilbibliothek rechts und klicken Sie ins Raster. Nach dem Klick auf den ersten Anschluss folgt eine gestrichelte Vorschau dem Mauszeiger. Klicken Sie auf den Zielanschluss, ins Raster für einen Knickpunkt oder auf eine Leitung für einen Abzweig.",
        "Der Editor sucht einen rechtwinkligen Weg um die Bauteile. Halten Sie beim Klick auf das Ziel Strg (auf dem Mac ⌘) gedrückt, um auch diagonale Segmente zuzulassen.",
        "Wählen Sie eine Leitung aus und ziehen Sie daran, um einen Knickpunkt zu setzen. Verschieben Sie markierte Knickpunkte durch Ziehen oder löschen Sie sie per Doppelklick. Kleine Bögen kennzeichnen Kreuzungen ohne elektrische Verbindung.",
        "Ziehen Sie einen Verbindungsknoten, um ihn zu verschieben. Ein Klick wählt ihn aus. Ein weiterer Klick darauf beginnt eine neue Leitung.",
        "Wählen Sie ein Symbol aus. Strg+R dreht es um 90°, Strg+E spiegelt es. Auf dem Mac verwenden Sie ⌘.",
        "Die Gewichte bestimmen den Anteil an den Gesamtpunkten. Für Bauteilwerte gilt der größere Wert aus absoluter Toleranz (SI) und relativer Toleranz (% des Musterwerts).",
    ]) {
        tips.append(node("li", {textContent: tip}));
    }
    help.append(node("summary", {textContent: "Hilfe zum Konfigurationsdialog"}), tips, node("a", {
        href: helpUrl,
        target: "_blank",
        rel: "noopener noreferrer",
        textContent: "Ausführliche Circuit-Hilfe",
    }), " · ", node("a", {
        href: helpUrl + "#bibliotheken",
        target: "_blank",
        rel: "noopener noreferrer",
        textContent: "Bibliotheken und Versionen",
    }));

    const palette = node("fieldset");
    palette.append(node("legend", {textContent: "Erlaubte Bauteile"}));
    const choices = node("div", {className: "circuit-symbol-list"});
    palette.append(choices);
    const checkboxes = new Map();
    let starterEditor;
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
            starterEditor?.setAllowed([...allowed]);
        });
    }

    const rules = node("fieldset");
    rules.append(node("legend", {textContent: "Bewertung"}));
    const settings = node("div", {className: "circuit-fields"});
    rules.append(settings);
    function number(label, initial, max) {
        const input = numberInput(max);
        input.value = initial;
        input.required = true;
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
    const status = statusLine();

    const panel = node("div", {className: "tab-panels circuit-editors"});
    const tabs = node("div", {className: "tab-buttons circuit-tabs"});
    const switchers = {
        starter: button("Startschaltung", () => showTab("starter")),
        solution: button("Musterlösung", () => showTab("solution")),
        configuration: button("Configuration", () => showTab("configuration")),
    };
    for (const control of Object.values(switchers)) {
        control.className = "tab-btn";
        tabs.append(control);
    }
    main.append(tabs, panel, status);
    section.append(main, help);

    const panels = {};
    for (const [key, diagram] of Object.entries(diagrams)) {
        const element = panels[key] = node("div");
        panel.append(element);
        const isSolution = key === "solution";
        const editorKinds = isSolution ? Object.keys(kinds) : [...allowed];
        const options = isSolution ? {
            editInputOutputs: true,
            canFitInputOutputs: count => count + diagrams.starter.topology.components
                .filter(part => part.kind !== inputOutputKind).length <= componentLimit,
        } : {inputOutputReference: diagrams.solution};
        openEditor(element, service, structuredClone(diagram), editorKinds, true, current => {
            diagrams[key] = current;
            save();
        }, options).then(controller => {
            if (isSolution) return;
            starterEditor = controller;
            syncStarter();
            starterEditor?.setAllowed([...allowed]);
        });
    }
    panels.configuration = node("div");
    if (LeTToCircuit.createBuildInfo) {
        panels.configuration.append(LeTToCircuit.createBuildInfo(service, [
            ["Konfigurationsskript", CIRCUIT_CONFIG_SCRIPT_COMMIT_HASH],
        ]));
    }
    panels.configuration.append(palette, rules);
    panel.append(panels.configuration);

    function circuitHelpUrl(...serviceBases) {
        for (const base of serviceBases) {
            if (typeof base !== "string" || !base.trim()) continue;
            try {
                const url = new URL(base, document.baseURI);
                const path = url.pathname.replace(/\/+$/, "");
                if ((url.protocol === "https:" || url.protocol === "http:") && path.endsWith("/plugincircuit")) {
                    return new URL(path + "/help", url.origin).href;
                }
            } catch (_) {
                // A missing or malformed service URL is covered by the same-origin route.
            }
        }
        return "/plugincircuit/help";
    }

    function showTab(key) {
        for (const [id, control] of Object.entries(switchers)) {
            const active = key === id;
            control.classList.toggle("active", active);
            control.setAttribute("aria-pressed", String(active));
            panels[id].hidden = !active;
        }
    }

    function syncRequiredKinds() {
        const starterKinds = new Set(diagrams.starter.topology.components.map(part => part.kind));
        const solutionKinds = new Set(diagrams.solution.topology.components.map(part => part.kind));
        const previous = [...allowed];
        for (const [kind, option] of checkboxes) {
            const referenceOnly = kind === inputOutputKind;
            const reason = solutionKinds.has(kind) ? "Bauteiltyp wird in der Musterlösung verwendet."
                : starterKinds.has(kind) ? "Bauteiltyp wird in der Startschaltung verwendet." : "";
            if (reason) allowed.add(kind);
            else if (referenceOnly) allowed.delete(kind);
            option.checked = allowed.has(kind);
            option.disabled = Boolean(reason) || referenceOnly;
            option.parentElement.title = reason || (referenceOnly ? "Wird in der Musterlösung platziert." : "");
        }
        if (allowed.size !== previous.length || previous.some(kind => !allowed.has(kind))) {
            starterEditor?.setAllowed([...allowed]);
        }
    }

    function syncStarter() {
        if (starterEditor) diagrams.starter = starterEditor.applyInputOutputs(diagrams.solution);
        else syncInputOutputs(diagrams.starter, diagrams.solution);
    }

    function save() {
        syncStarter();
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

    showTab("starter");
    save();
}
