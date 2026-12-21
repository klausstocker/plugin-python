"""Version 1 circuit documents and teacher/student configuration."""

from typing import Annotated, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator


Kind = Literal[
    "resistor", "potentiometer", "capacitor", "inductor", "diode", "zener",
    "transistor_npn", "transistor_pnp", "opamp", "valve", "voltage", "current", "input_output", "terminal", "ground",
]
Port = Literal["a", "b", "c", "e", "g", "w", "in_plus", "in_minus", "out", "v_plus", "v_minus"]
KINDS = get_args(Kind)
PORTS = dict.fromkeys(KINDS, ("a", "b")) | {
    "ground": ("a",),
    "input_output": ("a",),
    "terminal": ("a",),
    "potentiometer": ("a", "b", "w"),
    "transistor_npn": ("b", "c", "e"),
    "transistor_pnp": ("b", "c", "e"),
    "opamp": ("in_plus", "in_minus", "out", "v_plus", "v_minus"),
    "valve": ("a", "b", "g"),
}
POLARIZED = {"diode", "zener", "voltage", "current", "transistor_npn", "transistor_pnp", "opamp", "valve"}
VALUE_UNITS = {"resistor": "Ω", "potentiometer": "Ω", "capacitor": "F", "inductor": "H",
               "zener": "V", "voltage": "V", "current": "A"}
VALUE_KINDS = VALUE_UNITS.keys()

Id = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")]
Coordinate = Annotated[int, Field(ge=0, le=5000)]
Magnitude = Annotated[float, Field(ge=0, le=1e15, allow_inf_nan=False)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Point(Model):
    x: Coordinate
    y: Coordinate


class Placement(Point):
    rotation: Literal[0, 90, 180, 270] = 0
    mirrored: bool = False


class Component(Model):
    id: Id
    kind: Kind
    label: str | None = Field(default=None, min_length=1, max_length=32, pattern=r"^\S(?:[^\r\n]*\S)?$")
    value: Magnitude | None = None
    fixed: bool = False

    @property
    def is_fixed_terminal(self) -> bool:
        return self.kind == "input_output" or (self.kind == "terminal" and self.fixed)

    @model_validator(mode="after")
    def check_value(self):
        if self.fixed and self.kind != "terminal":
            raise ValueError("Only ports can be marked as fixed")
        if self.value is not None and self.kind not in VALUE_KINDS:
            raise ValueError("This component has no numeric value")
        return self


class Endpoint(Model):
    id: Id
    port: Port | None = None

    def key(self):
        return self.id, self.port


class Wire(Model):
    id: Id
    start: Endpoint
    end: Endpoint


class Topology(Model):
    components: list[Component] = Field(default_factory=list, max_length=40)
    junctions: list[Id] = Field(default_factory=list, max_length=80)
    wires: list[Wire] = Field(default_factory=list, max_length=160)


class Layout(Model):
    components: dict[Id, Placement] = Field(default_factory=dict, max_length=40)
    junctions: dict[Id, Point] = Field(default_factory=dict, max_length=80)
    wires: dict[Id, Annotated[list[Point], Field(max_length=32)]] = Field(default_factory=dict, max_length=160)
    wire_routes: dict[Id, Literal["normal", "orthogonal"]] = Field(default_factory=dict, max_length=160)


class Circuit(Model):
    version: Literal[1] = 1
    topology: Topology = Field(default_factory=Topology)
    layout: Layout = Field(default_factory=Layout)

    def fixed_terminals(self) -> set[tuple[str, Kind]]:
        return {(part.id, part.kind) for part in self.topology.components if part.is_fixed_terminal}

    @model_validator(mode="after")
    def validate_references(self):
        components = {component.id: component for component in self.topology.components}
        junctions = set(self.topology.junctions)
        wires = {wire.id for wire in self.topology.wires}
        ids = components.keys() | junctions | wires
        if len(ids) != len(self.topology.components) + len(self.topology.junctions) + len(self.topology.wires):
            raise ValueError("Duplicate circuit IDs")

        ports = {(component.id, port) for component in components.values() for port in PORTS[component.kind]}
        ports.update((junction, None) for junction in junctions)
        edges = set()
        for wire in self.topology.wires:
            a, b = wire.start.key(), wire.end.key()
            if a == b or a not in ports or b not in ports:
                raise ValueError("Invalid wire endpoint")
            edge = frozenset((a, b))
            if edge in edges:
                raise ValueError("Duplicate wire")
            edges.add(edge)

        if (self.layout.components.keys() - components.keys()
                or self.layout.junctions.keys() - junctions
                or self.layout.wires.keys() - wires
                or self.layout.wire_routes.keys() - wires):
            raise ValueError("Layout references an unknown circuit object")
        return self


class PublicConfig(Model):
    version: Literal[1] = 1
    value_error: Literal["missing_unit", "wrong_unit", "missing_variable", "invalid_value"] | None = Field(
        default=None, exclude_if=lambda value: value is None)
    edit_labels: bool = False
    edit_values: bool = True
    allowed: list[Kind] = Field(default_factory=lambda: list(KINDS), max_length=len(KINDS))
    starter: Circuit = Field(default_factory=Circuit)

    @model_validator(mode="after")
    def validate_palette(self):
        if len(set(self.allowed)) != len(self.allowed):
            raise ValueError("Duplicate palette entry")
        if any(component.kind not in self.allowed for component in self.starter.topology.components):
            raise ValueError("Starter uses a component outside the palette")
        return self


class Weights(Model):
    components: Magnitude = 2
    topology: Magnitude = 5
    values: Magnitude = 3
    labels: Magnitude = 0

    @model_validator(mode="after")
    def validate_total(self):
        if not (self.components or self.topology or self.values or self.labels):
            raise ValueError("At least one criterion must have a positive weight")
        return self


class Rules(Model):
    weights: Weights = Field(default_factory=Weights)
    relative_tolerance: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] = 0.05
    absolute_tolerance: Magnitude = 0


class TeacherConfig(Model):
    version: Literal[1]
    public: PublicConfig
    solution: Circuit
    rules: Rules

    @model_validator(mode="after")
    def validate_solution(self):
        if not any(component.kind != "ground" for component in self.solution.topology.components):
            raise ValueError("The reference circuit is empty")
        if self.solution.fixed_terminals() != self.public.starter.fixed_terminals():
            raise ValueError("Fixed terminals must match the starter circuit")
        for component in self.solution.topology.components:
            if component.kind not in self.public.allowed:
                raise ValueError("Reference uses a component outside the palette")
            if self.rules.weights.labels and component.kind not in ("terminal", "ground") and component.label is None:
                raise ValueError("Reference component is missing a label")
            if self.rules.weights.values and component.kind in VALUE_KINDS and component.value is None:
                raise ValueError("Reference component is missing a value")
        return self
