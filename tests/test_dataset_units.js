// Parser unit tests using Node's built-in runner, without a browser.
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');

const resources = path.join(__dirname, '..', 'plugins', 'programming', 'resources', 'plugins');
const pythonSource = readFileSync(path.join(resources, 'Python', 'PythonConfigScript.js'), 'utf8');
const tools = readFileSync(path.join(__dirname, '..', 'core', 'resources', 'plugins', 'plugintools.js'), 'utf8');
const python = vm.createContext({});
vm.runInContext(tools, python);
vm.runInContext(pythonSource.slice(
    pythonSource.indexOf('    function extractDatasetVariableValue('),
    pythonSource.indexOf('    function parseJsonObject(')
), python);
const sql = vm.createContext({window: {}});
vm.runInContext(tools, sql);
vm.runInContext(readFileSync(path.join(resources, 'SQL', 'SQLScript.js'), 'utf8'), sql);

for (const [plugin, extract] of [
    ['Python', variable => python.extractDatasetVariableValue(variable)],
    ['SQL', variable => sql.window.SQLPluginUI.datasetVariables({vars: {n: variable}})[0]]
]) {
    test(plugin + ': unitless numbers have empty units', () => {
        for (const text of ['1', '12', '100', '3.14', '-42', '+42', '1e3', '1e-3', '.25', '42.', ' 12 ']) {
            for (const json of [null, JSON.stringify({d: Number(text)})]) {
                const result = extract({calcErgebnisDto: {string: text, json}, ze: '10'});
                assert.equal(result.unit, '', text);
                assert.equal(result.value, Number(text), text);
            }
        }
    });

    test(plugin + ': defined units are preserved', () => {
        for (const text of ['12 m/s', '12m/s', '1e3 m/s', "12'm/s'"]) {
            assert.equal(extract({calcErgebnisDto: {string: text}}).unit, 'm/s', text);
        }
        assert.equal(extract({calcErgebnisDto: {string: '12', json: '{"d":12,"originalEinheitString":"m"}'}}).unit, 'm');
        assert.equal(extract({calcErgebnisDto: {string: '12'}, ze: 'm/s,10'}).unit, 'm/s');
    });
}
