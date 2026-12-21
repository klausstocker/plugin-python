// Unit tests with Node's built-in runner; no browser or third-party packages.
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');

const resources = path.join(__dirname, '..', 'plugins', 'programming', 'resources', 'plugins');
const source = (plugin, suffix = 'Script') =>
    readFileSync(path.join(resources, plugin, plugin + suffix + '.js'), 'utf8');

for (const plugin of ['Python', 'Cpp', 'SQL']) {
    new vm.Script(source(plugin, 'ConfigScript'));
    const context = vm.createContext({window: {}});
    vm.runInContext(readFileSync(path.join(__dirname, '..', 'core', 'resources', 'plugins', 'plugintools.js'), 'utf8'), context);
    vm.runInContext(source(plugin), context);
    assert.equal(typeof context['initPlugin' + plugin], 'function');
    const bind = (...args) => context.LeTToPluginClient.bindAnswer(plugin, ...args);
    const fixture = (value = '') => {
        const field = {value, isConnected: true};
        const parent = {getElementsByClassName: () => [field], parentElement: null};
        const container = {getElementsByClassName: () => [], parentElement: parent, isConnected: true};
        return {field, container};
    };

    test(plugin + ': switching starter code on a reused field discards the previous starter', () => {
        const {field, container} = fixture();
        const first = bind(container, 'question', 'starter A', true);
        assert.equal(first.initial, 'starter A');
        assert.equal(field.value, 'starter A');
        const second = bind(container, 'question', 'starter B', true);
        assert.equal(second.initial, 'starter B');
        assert.equal(field.value, 'starter B');
        first.set('late result from A');
        assert.equal(field.value, 'starter B');
    });

    test(plugin + ': saved answers survive initial rendering and repeated initialization', () => {
        const {field, container} = fixture('saved solution');
        const first = bind(container, 'question', 'starter', true);
        assert.equal(first.initial, 'saved solution');
        first.set('student edits');
        assert.equal(bind(container, 'question', 'starter', true).initial, 'student edits');
        assert.equal(field.value, 'student edits');
    });

    test(plugin + ': intentionally cleared code stays empty on repeated initialization', () => {
        const {container} = fixture();
        bind(container, 'question', 'starter', true).set('');
        assert.equal(bind(container, 'question', 'starter', true).initial, '');
    });

    test(plugin + ': a newly supplied server answer takes precedence on a reused field', () => {
        const {field, container} = fixture();
        bind(container, 'question', 'starter A', true);
        field.value = 'saved solution B';
        assert.equal(bind(container, 'question', 'starter B', true).initial, 'saved solution B');
    });

    test(plugin + ': answer lookup stays within the nearest question fragment', () => {
        const {field, container} = fixture('own solution');
        const other = {value: 'other solution'};
        container.parentElement.parentElement = {getElementsByClassName: () => [other, field]};
        assert.equal(bind(container, 'question', 'starter', true).initial, 'own solution');
        assert.equal(other.value, 'other solution');
    });

    test(plugin + ': ambiguous fields never select the first answer', () => {
        const {field, container} = fixture('other solution');
        container.parentElement.getElementsByClassName = () => [field, {value: 'another solution'}];
        const answer = bind(container, 'question', 'starter', true);
        assert.equal(answer.initial, 'starter');
        answer.set('edit');
        assert.equal(field.value, 'other solution');
    });

    test(plugin + ': removed editors cannot write into retained answer fields', () => {
        const {field, container} = fixture();
        const answer = bind(container, 'question', 'starter', true);
        container.isConnected = false;
        answer.set('late edit');
        assert.equal(field.value, 'starter');
    });

    test(plugin + ': read-only views do not modify submitted answers', () => {
        const {field, container} = fixture('saved solution');
        const answer = bind(container, 'question', 'starter', false);
        assert.equal(answer.initial, 'saved solution');
        answer.set('edit');
        assert.equal(field.value, 'saved solution');
        assert.equal(field._pluginCodeAnswer, undefined);
    });
}

function loadCircuit() {
    const context = vm.createContext({window: {}, document: {}, structuredClone});
    const scripts = path.join(__dirname, '..', 'plugins', 'circuit', 'resources', 'plugins', 'Circuit');
    vm.runInContext(readFileSync(path.join(__dirname, '..', 'core', 'resources', 'plugins', 'plugintools.js'), 'utf8'), context);
    for (const script of ['CircuitScript.js', 'CircuitConfigScript.js']) {
        vm.runInContext(readFileSync(path.join(scripts, script), 'utf8'), context);
    }
    return context.LeTToCircuit;
}

test('Circuit: a missing palette allows all kinds while an empty palette stays empty', () => {
    const circuit = loadCircuit();
    const defaults = circuit.readPublicConfig();
    assert.deepEqual([...defaults.allowed], Object.keys(circuit.kinds));
    assert.deepEqual(defaults.starter, circuit.empty());
    const starter = circuit.empty();
    starter.topology.junctions.push('junction1');
    const configured = circuit.readPublicConfig({allowed: [], starter: JSON.stringify(starter)});
    assert.deepEqual([...configured.allowed], []);
    assert.deepEqual(configured.starter, starter);
});

test('Circuit: reset restores an independent copy of the public starter after loading a saved answer', () => {
    const {empty, studentDiagram} = loadCircuit();
    const starter = empty();
    starter.topology.components.push({id: 'p', kind: 'terminal', fixed: true, label: 'IN'},
        {id: 'r', kind: 'resistor', label: 'Load', value: 500});
    starter.topology.wires.push({id: 'w', start: {id: 'p', port: 'a'}, end: {id: 'r', port: 'a'}});
    starter.layout.components.r = {x: 90, y: 30, rotation: 90};
    starter.layout.wires.w = [{x: 60, y: 30}];
    const options = {editLabels: false, editValues: false};
    const saved = studentDiagram(starter, JSON.stringify(empty()), options);
    assert.equal(saved.topology.components.length, 1);
    const reset = studentDiagram(starter, null, options);
    assert.equal(reset.topology.components[0].label, 'IN');
    assert.deepEqual(reset.topology.components[1], {id: 'r', kind: 'resistor', label: 'R1'});
    reset.layout.components.r.rotation = 180;
    reset.layout.wires.w[0].x = 120;
    reset.topology.wires.pop();
    const next = studentDiagram(starter, null, options);
    assert.equal(next.layout.components.r.rotation, 90);
    assert.equal(next.layout.wires.w[0].x, 60);
    assert.equal(next.topology.wires.length, 1);
    assert.equal(starter.topology.components[1].value, 500);
    assert.equal(studentDiagram(empty(), null, options).topology.components.length, 0);
});

test('Circuit: fixed inputs require the correct unit, including at zero', () => {
    const {parseComponentValue: parse} = loadCircuit();
    for (const raw of ['10', '0', '1,5', '100e-9']) {
        assert.match(parse(raw, 'F').error, /Einheit fehlt/);
        assert.match(parse(raw, 'F', true).error, /Einheit fehlt/);
    }
    assert.equal(parse(' ', 'F').value, null);
    assert.equal(parse('4,7 kOhm', 'Ω').value, 4700);
    assert.equal(parse('100nF', 'F').value, 1e-7);
    assert.equal(parse('1e-3 H', 'H').value, 0.001);
    assert.equal(parse('1.5 uA', 'A').value, 1.5e-6);
    assert.equal(parse('0 V', 'V').value, 0);
    for (const text of ['3 A', '-1 V', '1e500 V', 'NaN V', '4 V/V', '1e-600 V']) {
        assert.ok(parse(text, 'V').error);
    }
});

test('Circuit: only teachers can enter references and see which variable has no unit', () => {
    const {parseComponentValue: parse, variableIssue} = loadCircuit();
    for (const value of ['{R1}', '{=Rf}']) {
        assert.ok(parse(value, 'Ω').error);
        assert.equal(parse(value, 'Ω', true).value, value);
        const part = {kind: 'resistor', label: 'R2', value};
        assert.equal(variableIssue(part, {[value]: 'Ω'}), '');
        assert.match(variableIssue(part, {[value]: 'missing_unit'}), /R2 .*keine Einheit.*Ω/);
        assert.match(variableIssue(part, {[value]: 'V'}), /falsche Einheit/);
        assert.equal(variableIssue(part, {}), '');
    }
    assert.ok(parse('{=a+b}', 'Ω', true).error);
    assert.match(variableIssue({kind: 'resistor', id: 'r', value: '{=a+b}'}, {}), /Variablenreferenz/);
});

test('Circuit: generated designators reserve existing labels and share prefixes across transistor types', () => {
    const {empty, prepareComponents, readPublicConfig} = loadCircuit();
    const diagram = empty();
    const parts = diagram.topology.components = [
        {kind: 'resistor', value: 500}, {kind: 'resistor', label: 'R1'},
        {kind: 'transistor_pnp'}, {kind: 'transistor_npn'}, {kind: 'inductor', label: 'Coil', value: 0.1},
    ];
    prepareComponents(diagram);
    assert.deepEqual(parts.map(p => p.label), ['R2', 'R1', 'T1', 'T2', 'Coil']);
    prepareComponents(diagram, readPublicConfig({edit_labels: true, edit_values: false}));
    assert.equal(parts[4].label, 'Coil');
    assert.ok(parts.every(p => !('value' in p)));
    prepareComponents(diagram, readPublicConfig({}));
    assert.deepEqual(parts.map(p => p.label), ['R2', 'R1', 'T1', 'T2', 'L1']);
});

test('Circuit: generic labels survive gaps and repair duplicates without renumbering other parts', () => {
    const {empty, prepareComponents, readPublicConfig} = loadCircuit();
    const diagram = empty();
    const parts = diagram.topology.components = [
        {kind: 'resistor', label: 'R8'}, {kind: 'potentiometer', label: 'R8'},
        {kind: 'resistor', label: 'R3'}, {kind: 'inductor', label: 'R7'},
    ];
    const settings = readPublicConfig({});
    prepareComponents(diagram, settings);
    assert.equal(parts[0].label, 'R8');
    assert.equal(parts[2].label, 'R3');
    assert.match(parts[3].label, /^L\d+$/);
    assert.equal(new Set(parts.map(p => p.label)).size, parts.length);
    parts.splice(1, 1);
    const saved = parts.map(p => p.label);
    prepareComponents(diagram, settings);
    assert.deepEqual(parts.map(p => p.label), saved);
});

test('Circuit: all ground symbols share the unnumbered GND designation', () => {
    const {empty, prepareComponents} = loadCircuit();
    for (const editLabels of [true, false]) {
        const diagram = empty();
        const parts = diagram.topology.components = [
            {kind: 'ground', label: 'GND1'}, {kind: 'ground', label: 'GND2'},
            {kind: 'ground'}, {kind: 'resistor'},
        ];
        prepareComponents(diagram, {editLabels});
        assert.deepEqual(parts.map(p => p.label), ['GND', 'GND', 'GND', 'R1']);
    }
});

test('Circuit: SI prefixes preserve the stored base value', () => {
    const {displayValue, scaleValue} = loadCircuit();
    for (const [value, unit, expected] of [[0.1, 'H', '100 mH'], [1e-6, 'F', '1 µF'],
        [4.7e-9, 'F', '4.7 nF'], [1500, 'Ω', '1.5 kΩ'], [0, 'A', '0 A'], [1e-12, 'F', '1 pF']]) {
        const shown = displayValue(value, unit);
        assert.equal(shown.number + ' ' + shown.unit, expected);
        assert.equal(scaleValue(shown.number, shown.power), value);
    }
});

test('Circuit: the configuration service fallback has lower priority than both DTO addresses', () => {
    const {serviceBase} = loadCircuit();
    const params = {serviceBase: '/params/'};
    assert.equal(serviceBase({serviceBase: '/direct/', params}, '/config/'), '/direct');
    assert.equal(serviceBase({params}, '/config/'), '/params');
    assert.equal(serviceBase({}, '/config/'), '/config');
    assert.equal(serviceBase({}), '/plugincircuit');
});

test('Circuit: routing follows the physical side of each rotated and mirrored terminal', () => {
    const {componentPorts} = loadCircuit();
    const sides = (kind, position) => Object.fromEntries(componentPorts(kind, position)
        .map(port => [port.id, port.direction]));
    assert.deepEqual(sides('resistor', {}), {a: 'left', b: 'right'});
    assert.deepEqual(sides('resistor', {rotation: 180}), {a: 'right', b: 'left'});
    assert.deepEqual(sides('opamp', {rotation: 90, mirrored: true}), {
        in_plus: 'bottom', in_minus: 'bottom', out: 'top', v_plus: 'right', v_minus: 'left',
    });
    assert.deepEqual(sides('potentiometer', {rotation: 270}), {a: 'bottom', b: 'top', w: 'left'});
    const collector = componentPorts('transistor_npn', {mirrored: true}).find(port => port.id === 'c');
    assert.deepEqual({...collector}, {id: 'c', x: 10, y: 0, direction: 'top'});
});

test('Circuit: source marks follow terminal a and default orientations only apply on placement', () => {
    const {kinds, componentPorts, read, empty} = loadCircuit();
    for (const kind of ['voltage', 'current']) {
        assert.equal(kinds[kind].rotation, 90);
        for (const mirrored of [false, true]) {
            const sides = mirrored ? ['right', 'bottom', 'left', 'top'] : ['left', 'top', 'right', 'bottom'];
            for (const [index, rotation] of [0, 90, 180, 270].entries()) {
                const [a] = componentPorts(kind, {mirrored, rotation});
                assert.equal(a.id, 'a');
                assert.equal(a.direction, sides[index]);
            }
        }
    }
    assert.equal(kinds.current.marker.fill, '#DC2626');
    assert.equal(kinds.voltage.marker.stroke, '#DC2626');
    assert.equal(kinds.capacitor.rotation, 90);
    const old = empty();
    old.topology.components.push({kind: 'voltage', id: 'V'});
    old.layout.components.V = {x: 30, y: 80, rotation: 0};
    assert.equal(read(JSON.stringify(old)).layout.components.V.rotation, 0);
});

test('Circuit: only fixed ports are synchronized and free port names are optional', () => {
    const {empty, prepareComponents, syncInputOutputs, componentPorts} = loadCircuit();
    const solution = empty(), starter = empty();
    solution.topology.components.push({id: 'p', kind: 'terminal', fixed: true},
        {id: 'q', kind: 'terminal'}, {id: 'io', kind: 'input_output'});
    prepareComponents(solution);
    assert.equal(solution.topology.components[1].label, undefined);
    assert.equal(componentPorts('terminal', {mirrored: true}).length, 1);
    assert.equal(componentPorts('terminal', {mirrored: true})[0].direction, 'left');
    assert.equal(syncInputOutputs(starter, solution), true);
    assert.deepEqual([...starter.topology.components.map(p => p.id)], ['p', 'io']);
    solution.topology.components[0].label = '−Ub';
    syncInputOutputs(starter, solution);
    assert.equal(starter.topology.components[0].label, '−Ub');
    starter.topology.wires.push({id: 'w', start: {id: 'p'}, end: {id: 'io'}});
    solution.topology.components[0].fixed = false;
    syncInputOutputs(starter, solution);
    assert.equal(starter.topology.wires.length, 0);
    assert.equal(starter.topology.components.length, 1);
});

test('Circuit: direct runs, elbows, label and junction avoidance, and collinear bends', () => {
    const {shortRoute, compactPath} = loadCircuit();
    const start = {x: 20, y: 40}, end = {x: 150, y: 40};
    const points = route => Array.from(route, p => [p.x, p.y]);
    assert.deepEqual(points(shortRoute(start, end, 'right', 'left', [])), [[20, 40], [150, 40]]);
    assert.deepEqual(points(shortRoute(start, {x: 150, y: 80}, 'right', 'top', [])),
        [[20, 40], [150, 40], [150, 80]]);
    const boxes = [{left: 55, right: 85, top: 20, bottom: 60},
        {left: 90, right: 120, top: 10, bottom: 35}, {left: 95, right: 105, top: 65, bottom: 75}];
    const detour = shortRoute(start, end, null, null, boxes);
    assert.equal(detour.length, 4);
    assert.equal(detour[1].y, 80);
    assert.deepEqual(points(compactPath([start, start, {x: 60, y: 40}, end, {x: 150, y: 80}])),
        [[20, 40], [150, 40], [150, 80]]);
    const crossing = [{left: 70, right: 70, top: 60, bottom: 100}];
    assert.deepEqual(points(shortRoute(start, {x: 150, y: 80}, null, null, [], crossing)),
        [[20, 40], [150, 40], [150, 80]]);
});

test('Circuit: metro keeps diagonal legs but removes clear detours between aligned manual points', () => {
    const {straightenLegs} = loadCircuit();
    const via = [{x: 110, y: 130}, {x: 280, y: 130}];
    const route = [{x: 90, y: 40}, {x: 100, y: 40}, {x: 110, y: 50}, via[0],
        {x: 120, y: 140}, {x: 270, y: 140}, via[1], {x: 290, y: 130}];
    assert.deepEqual([...straightenLegs(route, via, 'right', 'left', [])],
        [...route.slice(0, 4), ...route.slice(6)]);
    const label = {left: 140, top: 105, right: 180, bottom: 135};
    assert.deepEqual([...straightenLegs(route, via, 'right', 'left', [label])], route);
});

test('SQL: only the latest dialog initializes after shared support finishes loading', async () => {
    let finish;
    const pending = new Promise(resolve => { finish = resolve; });
    const container = {isConnected: true};
    const reachedCurrentDialog = new Error('current dialog reached');
    let fieldReads = 0;
    const context = vm.createContext({
        window: {sqlPluginSupportPromise: pending},
        document: {
            getElementById: () => container,
            querySelector() { fieldReads++; throw reachedCurrentDialog; }
        }
    });
    vm.runInContext(readFileSync(path.join(__dirname, '..', 'core', 'resources', 'plugins', 'plugintools.js'), 'utf8'), context);
    vm.runInContext(source('SQL', 'ConfigScript'), context);
    const first = context.configPluginSQL('{}');
    const second = context.configPluginSQL('{}');
    context.window.SQLPluginUI = {};
    finish();
    await first;
    await assert.rejects(second, error => error === reachedCurrentDialog);
    assert.equal(fieldReads, 1);
});

for (const plugin of ['Python', 'Cpp']) {
    test(plugin + ': deleting the last upload frees its name and saves an empty file list', async () => {
        const script = source(plugin, 'ConfigScript');
        const importButton = {getAttribute: () => 'upload'};
        const deleteButton = {getAttribute: () => 'delete'};
        const list = {querySelectorAll: () => []};
        const upload = {files: [new File(['test content'], 'revision.txt')]};
        const events = [];
        const requests = [];
        const configField = {
            value: '{}',
            dispatchEvent(event) {
                events.push({type: event.type, bubbles: event.bubbles, files: saved()});
            }
        };
        const saved = () => JSON.parse(configField.value).files;
        let uploads = 0;
        const context = vm.createContext({
            configField, state: {files: {}}, questionConfigDto: {}, datasetVariables: [], Event,
            serviceBase: '/plugin' + plugin.toLowerCase(), FormData,
            rest: {authorization: async () => ({Authorization: 'Bearer test-token'})},
            ids: {rootClass: 'config', fileListId: 'list', fileUploadId: 'upload'},
            document: {
                getElementById: id => id === 'list' ? list : upload,
                querySelector: () => ({querySelectorAll: () => [importButton, deleteButton]})
            },
            fetch: async (url, options) => {
                requests.push({url, options});
                return {ok: true, json: async () => ({displayName: 'revision.txt', storedName: 'file-' + ++uploads, size: 42})};
            },
            syncOptionsStateFromInputs() {}, getPreviewCode: () => '', getUnitCode: () => '',
            parseCpuTimeValue: Number, parseWeightValue: Number
        });
        vm.runInContext(readFileSync(path.join(__dirname, '..', 'core', 'resources', 'plugins', 'plugintools.js'), 'utf8'), context);
        for (const [start, end] of [
            ['function parseJsonObject(', 'function parseQuestionConfigDto('],
            ['function setupFileTab(', 'async function setupBuildInfo('],
            ['function buildQuestionConfigDtoPayload(', 'async function renderHelp(']
        ]) vm.runInContext(script.slice(script.indexOf(start), script.indexOf(end)), context);
        context.setupFileTab();
        await importButton.onclick();
        const previous = JSON.parse(configField.value);
        events.length = 0;
        await deleteButton.onclick();
        assert.deepEqual(saved(), {});
        assert.deepEqual(events, [
            {type: 'input', bubbles: true, files: {}},
            {type: 'change', bubbles: true, files: {}}
        ]);
        assert.deepEqual(Object.keys(context.buildQuestionConfigDtoPayload().files), []);
        const reopened = context.parseConfig(configField.value, previous);
        assert.deepEqual(Object.keys(reopened.files), []);
        context.state.files = reopened.files;
        context.setupFileTab();
        await importButton.onclick();
        assert.deepEqual(saved(), {'revision.txt': {storedName: 'file-2', size: 42}});
        await importButton.onclick();
        assert.deepEqual(Object.keys(saved()), ['revision.txt', 'revision-2.txt']);
        await deleteButton.onclick();
        assert.deepEqual(Object.keys(saved()), ['revision.txt']);
        assert.equal(requests.length, 3);
        for (const {url, options} of requests) {
            assert.equal(url, '/plugin' + plugin.toLowerCase() + '/files/upload');
            assert.equal(options.method, 'POST');
            assert.equal(options.credentials, 'include');
            assert.equal(options.headers.Authorization, 'Bearer test-token');
            assert.equal(options.body.get('file').name, 'revision.txt');
        }
    });
}

for (const plugin of ['Python', 'Cpp']) {
    // Exercise the production async initializer in isolation from layout/network code.
    const script = source(plugin, 'ConfigScript');
    const start = script.indexOf('async function setupEditors(');
    const end = script.indexOf('\n    function fallbackTextArea(', start);
    const initializer = script.slice(start, end);
    test(plugin + ': a delayed example list ignores a closed dialog', async () => {
        let finish;
        const pending = new Promise(resolve => { finish = resolve; });
        const select = {isConnected: true, innerHTML: 'old options'};
        const button = {isConnected: true};
        const context = vm.createContext({
            ids: {exampleSelectId: 'select', exampleApplyId: 'button'},
            document: {getElementById: id => id === 'select' ? select : button},
            requestExample: () => pending
        });
        const examplesStart = script.indexOf('async function setupExamples(');
        const examplesEnd = script.indexOf('\n    function ', examplesStart);
        vm.runInContext(script.slice(examplesStart, examplesEnd), context);
        const loading = context.setupExamples();
        select.isConnected = button.isConnected = false;
        finish({count: 0});
        await loading;
        assert.equal(select.innerHTML, 'old options');
    });
    const fixture = (available = true) => {
        let finish;
        const pending = new Promise(resolve => { finish = () => resolve(available); });
        const elements = {unit: {isConnected: true}, preview: {isConnected: true}};
        const writes = [];
        const themes = [];
        const context = vm.createContext({
            ids: {unitEditorId: 'unit', previewEditorId: 'preview'},
            document: {getElementById: id => elements[id]},
            ensureAceLoaded: () => pending,
            window: {ace: true}, updateTheme() {},
            state: {validation: 'test A', indication: 'starter A'},
            unitEditor: null, previewEditor: null, editorAccess: {},
            refreshFormat() {}, saveConfig() {},
            fallbackTextArea: (id, value) => writes.push([elements[id], value]),
            fallbackTextAreaSetter() {},
            ace: {edit: element => ({setTheme: theme => themes.push(theme), session: {
                setMode() {}, setValue: value => writes.push([element, value]), on() {}
            }})}
        });
        vm.runInContext(initializer, context);
        return {context, elements, writes, themes, finish};
    };

    for (const available of [true, false]) {
        test(plugin + ': a delayed initializer ignores replaced dialog elements (Ace=' + available + ')', async () => {
            const {context, elements, writes, themes, finish} = fixture(available);
            const pending = context.setupEditors('test A', 'starter A');
            elements.unit.isConnected = elements.preview.isConnected = false;
            elements.unit = {isConnected: true};
            elements.preview = {isConnected: true};
            finish();
            await pending;
            assert.deepEqual(writes, []);
            assert.deepEqual(themes, []);
        });

        test(plugin + ': loading an example before Ace finishes uses the latest code (Ace=' + available + ')', async () => {
            const {context, elements, writes, themes, finish} = fixture(available);
            const pending = context.setupEditors('test A', 'starter A');
            context.state.validation = 'test B';
            context.state.indication = 'starter B';
            finish();
            await pending;
            assert.deepEqual(writes, [[elements.unit, 'test B'], [elements.preview, 'starter B']]);
            assert.deepEqual(themes, available ? ['ace/theme/chrome', 'ace/theme/chrome'] : []);
        });
    }
}
