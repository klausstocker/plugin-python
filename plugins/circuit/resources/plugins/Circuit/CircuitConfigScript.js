function configPluginCircuit(dtoString) {
    const dto = JSON.parse(dtoString || "{}");
    const container = document.getElementById("configform_div");
    const client = LeTToPluginClient;
    const field = client.configField();
    if (!container || !field) return;

    const {button, empty, kinds, node, openEditor, read, root} = LeTToCircuit;
    const parse = client.parseJsonValue;
    const fromField = parse(field.value);
    const original = fromField?.version ? fromField : parse(dto.config || dto.params?.config) || {};
    const allowed = new Set(original.public?.allowed || Object.keys(kinds));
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
    window.PluginConfigTheme?.apply(section);
    const help = node("details", {className: "circuit-config-help"});
    const tips = node("ul");
    for (const tip of [
        "Wählen Sie die erlaubten Bauteile aus. Die Startschaltung ist die Vorlage für die Lernenden. Zeichnen Sie die richtige Schaltung unter „Musterlösung“.",
        "Wählen Sie ein Bauteil und klicken Sie ins Raster. Klicken Sie zum Verdrahten auf zwei Anschlüsse. Beim Verdrahten setzen Klicks ins Raster Knickpunkte und Klicks auf eine Leitung Abzweigungen.",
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
    const choices = node("div", {className: "circuit-fields"});
    palette.append(choices);
    for (const [kind, [label]] of Object.entries(kinds)) {
        const option = node("input", {type: "checkbox", checked: allowed.has(kind)});
        const wrapper = node("label");
        wrapper.append(option, label);
        choices.append(wrapper);
        option.addEventListener("change", () => {
            if (option.checked) allowed.add(kind);
            else allowed.delete(kind);
            save();
            for (const editor of Object.values(editors)) editor.controller?.setAllowed([...allowed]);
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

    const panel = node("div");
    const tabs = node("div", {className: "circuit-tabs"});
    const switchers = {
        starter: button("Startschaltung", () => showEditor("starter")),
        solution: button("Musterlösung", () => showEditor("solution")),
    };
    tabs.append(...Object.values(switchers));
    section.append(help, palette, rules, status, tabs, panel);

    const editors = {};
    for (const [key, diagram] of Object.entries(diagrams)) {
        const element = node("div");
        panel.append(element);
        const editor = editors[key] = {element};
        openEditor(element, service, structuredClone(diagram), [...allowed], true, current => {
            diagrams[key] = current;
            save();
        }).then(controller => {
            editor.controller = controller;
            controller?.setAllowed([...allowed]);
        });
    }

    function showEditor(key) {
        for (const [id, control] of Object.entries(switchers)) {
            control.setAttribute("aria-pressed", String(key === id));
            editors[id].element.hidden = key !== id;
        }
    }

    function save() {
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
        } else if (weights.values && diagrams.solution.topology.components.some(part => kinds[part.kind]?.[1] && part.value == null)) {
            status.textContent = "Mindestens ein Bauteilwert in der Musterlösung fehlt.";
        } else {
            status.textContent = "";
        }
    }

    showEditor("starter");
    save();
}
