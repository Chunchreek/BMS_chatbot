import cadquery as cq
from cadquery import exporters
import os


class PrismaticPackCAD:
    """
    Parametric CAD generator for prismatic Li-ion battery pack
    including holder + prismatic cells + busbars.
    """

    # ---------------------------------------------------------
    # INITIALIZATION (all parameters configurable)
    # ---------------------------------------------------------
    def __init__(
        self,
        output_dir=r"D:\Desktop\\Projects\\Chatbot\BackEnd\\output",
        rows=8,
        cols=8,
        prism_width=72,
        prism_depth=10.0,
        prism_height=207,
        terminal_diameter=6.0,
        terminal_spacing=14.0,
        terminal_height=2.0,
        prism_fillet=5.0,
        spacing=2.5,
        wall_thickness=3.0,
        base_thickness=5.0,
        clearance=0.5,
        holder_height=15.0,
    ):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

        self.rows = rows
        self.cols = cols

        # Prismatic cell params
        self.prism_width = prism_width
        self.prism_depth = prism_depth
        self.prism_height = prism_height
        self.terminal_diameter = terminal_diameter
        self.terminal_spacing = terminal_spacing
        self.terminal_height = terminal_height
        self.prism_fillet = prism_fillet

        # Holder params
        self.spacing = spacing
        self.wall_thickness = wall_thickness
        self.base_thickness = base_thickness
        self.clearance = clearance
        self.holder_height = holder_height

    # ---------------------------------------------------------
    # PRISMATIC CELL
    # ---------------------------------------------------------
    def make_prismatic_cell(self):
        width = self.prism_width
        depth = self.prism_depth
        height = self.prism_height
        fillet_radius = self.prism_fillet
        terminal_diameter = self.terminal_diameter
        terminal_h = self.terminal_height
        terminal_spacing = self.terminal_spacing

        body = cq.Workplane("XY").box(width, depth, height, centered=(True, True, False))

        # Optional fillet
        try:
            body = body.edges("|Z and (Top or Bottom)").fillet(fillet_radius)
        except:
            pass

        # Terminals
        t_offset = terminal_spacing / 2

        pos_terminal = (
            cq.Workplane("XY")
            .center(-t_offset, 0)
            .circle(terminal_diameter / 2)
            .extrude(terminal_h)
            .translate((0, 0, height))
        )

        neg_terminal = (
            cq.Workplane("XY")
            .center(t_offset, 0)
            .circle(terminal_diameter / 2)
            .extrude(terminal_h)
            .translate((0, 0, height))
        )

        return body.union(pos_terminal).union(neg_terminal)

    # ---------------------------------------------------------
    # HOLDER
    # ---------------------------------------------------------
    def make_cell_holder(self):
        rows = self.rows
        cols = self.cols
        sx = self.prism_width
        sy = self.prism_depth
        spacing = self.spacing
        wall_thickness = self.wall_thickness
        base_thickness = self.base_thickness
        clearance = self.clearance
        holder_height = self.holder_height

        pack_width = cols * (sx + spacing) - spacing
        pack_depth = rows * (sy + spacing) - spacing

        holder_length = pack_width + 2 * wall_thickness
        holder_width = pack_depth + 2 * wall_thickness

        holder = (
            cq.Workplane("XY")
            .box(holder_length, holder_width, base_thickness, centered=False)
        )

        # SIDE WALLS
        wall_height = holder_height

        left_wall = (
            cq.Workplane("XY")
            .box(wall_thickness, holder_width, wall_height, centered=False)
            .translate((0, 0, base_thickness))
        )
        right_wall = (
            cq.Workplane("XY")
            .box(wall_thickness, holder_width, wall_height, centered=False)
            .translate((holder_length - wall_thickness, 0, base_thickness))
        )
        front_wall = (
            cq.Workplane("XY")
            .box(holder_length, wall_thickness, wall_height, centered=False)
            .translate((0, 0, base_thickness))
        )
        back_wall = (
            cq.Workplane("XY")
            .box(holder_length, wall_thickness, wall_height, centered=False)
            .translate((0, holder_width - wall_thickness, base_thickness))
        )

        holder = (
            holder.union(left_wall)
            .union(right_wall)
            .union(front_wall)
            .union(back_wall)
        )

        # RIBS
        rib_thickness = 1.5

        for j in range(cols - 1):
            x = wall_thickness + (j + 1) * (sx + spacing)
            rib = (
                cq.Workplane("XY")
                .center(x, holder_width / 2)
                .rect(rib_thickness, holder_width)
                .extrude(wall_height)
                .translate((0, 0, base_thickness))
            )
            holder = holder.union(rib)

        for i in range(rows - 1):
            y = wall_thickness + (i + 1) * (sy + spacing)
            rib = (
                cq.Workplane("XY")
                .center(holder_length / 2, y)
                .rect(holder_length, rib_thickness)
                .extrude(wall_height)
                .translate((0, 0, base_thickness))
            )
            holder = holder.union(rib)

        return holder

    # ---------------------------------------------------------
    # BUSBARS
    # ---------------------------------------------------------
    def make_busbars(self):
        rows = self.rows
        cols = self.cols
        sx = self.prism_width
        sy = self.prism_depth
        spacing = self.spacing
        wall_thickness = self.wall_thickness
        terminal_spacing = self.terminal_spacing
        terminal_h = self.terminal_height
        holder_height = self.holder_height
        cell_height = self.prism_height

        bar_width = 10.0
        bar_thickness = 1.0
        pad_diameter = 4.0
        pad_height = 1.5
        pad_hole_diameter = 1.5

        bars_combined = None

        pack_depth = rows * (sy + spacing) - spacing
        pack_y_center = wall_thickness + pack_depth / 2

        bar_length_y = pack_depth
        t_offset = terminal_spacing / 2

        z_offset = holder_height + cell_height + terminal_h

        for j in range(cols):
            col_x_center = wall_thickness + j * (sx + spacing) + sx / 2

            for side in (-1, 1):
                bar_x = col_x_center + side * t_offset

                bar = (
                    cq.Workplane("XY")
                    .center(bar_x, pack_y_center)
                    .box(bar_width, bar_length_y, bar_thickness, centered=(True, True, False))
                    .translate((0, 0, z_offset))
                )

                # PADS
                for i in range(rows):
                    y = wall_thickness + i * (sy + spacing) + sy / 2

                    pad = (
                        cq.Workplane("XY")
                        .center(bar_x, y)
                        .circle(pad_diameter / 2)
                        .extrude(pad_height)
                        .translate((0, 0, z_offset + bar_thickness))
                    )

                    hole = (
                        cq.Workplane("XY")
                        .center(bar_x, y)
                        .circle(pad_hole_diameter / 2)
                        .extrude(bar_thickness + pad_height + 1.0)
                        .translate((0, 0, z_offset))
                    )

                    bar = bar.union(pad).cut(hole)

                bars_combined = bar if bars_combined is None else bars_combined.union(bar)

        return bars_combined

    # ---------------------------------------------------------
    # ASSEMBLE
    # ---------------------------------------------------------
    def assemble_pack(self):
        holder = self.make_cell_holder()
        assembly = holder

        sx = self.prism_width
        sy = self.prism_depth

        for i in range(self.rows):
            for j in range(self.cols):
                x = self.wall_thickness + j * (sx + self.spacing) + sx / 2
                y = self.wall_thickness + i * (sy + self.spacing) + sy / 2
                z = self.holder_height

                cell = self.make_prismatic_cell().translate((x, y, z))
                assembly = assembly.union(cell)

        busbars = self.make_busbars()
        assembly = assembly.union(busbars)

        return assembly

    # ---------------------------------------------------------
    # EXPORT
    # ---------------------------------------------------------
    def generate(self, filename="prismatic_pack.step"):
        filepath = os.path.join(self.output_dir, filename)
        pack = self.assemble_pack()
        exporters.export(pack, filepath)
        return filepath


# ---------------------------------------------------------
# MAIN USAGE
# ---------------------------------------------------------
