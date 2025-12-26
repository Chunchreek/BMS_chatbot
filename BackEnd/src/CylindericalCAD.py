import cadquery as cq
from cadquery import exporters
import os


class CylindricalPackCAD:
    """
    Class to generate cylindrical battery pack CAD with holder + busbars.
    """

    def __init__(
        self,
        output_dir=r"D:\Desktop\\Projects\\Chatbot\BackEnd\\output",
        rows=8,
        cols=8,
        cell_diameter=21.0,
        cell_height=70.0,
        terminal_height=6.0,
        terminal_diameter=20.0,
        neg_ring_dia=19.0,
        edge_fillet=1.0,
        case_thickness=0.35,
        spacing=2.5,
        wall_thickness=3.0,
        base_thickness=5.0,
        clearance=0.5,
        holder_height=15.0,
        busbar_thickness=1.0,
        busbar_width=3.0,
    ):
        # Save parameters
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

        self.rows = rows
        self.cols = cols

        # Cell
        self.cell_diameter = cell_diameter
        self.cell_height = cell_height
        self.terminal_height = terminal_height
        self.terminal_diameter = terminal_diameter
        self.neg_ring_dia = neg_ring_dia
        self.edge_fillet = edge_fillet
        self.case_thickness = case_thickness

        # Holder
        self.spacing = spacing
        self.wall_thickness = wall_thickness
        self.base_thickness = base_thickness
        self.clearance = clearance
        self.holder_height = holder_height

        # Busbar
        self.busbar_thickness = busbar_thickness
        self.busbar_width = busbar_width

    # =========================================================
    # CYLINDRICAL CELL
    # =========================================================
    def make_cylindrical_cell(self):
        """Create a simple cylindrical Li-Ion cell."""
        body = cq.Workplane("XY").circle(self.cell_diameter / 2).extrude(self.cell_height)

        # Positive terminal
        terminal = (
            cq.Workplane("XY")
            .transformed(offset=(0, 0, self.cell_height))
            .circle(self.terminal_diameter / 2)
            .extrude(self.terminal_height)
        )

        # Negative ring
        ring_height = 0.6
        ring = (
            cq.Workplane("XY")
            .transformed(offset=(0, 0, self.cell_height - ring_height))
            .circle(self.neg_ring_dia / 2)
            .extrude(ring_height)
        )

        cell = body.union(terminal).union(ring)

        # Fillet edges
        try:
            cell = cell.edges("|Z and (Top or Bottom)").fillet(self.edge_fillet)
        except:
            pass

        return cell

    # =========================================================
    # HOLDER
    # =========================================================
    def make_cell_holder(self):
        pack_width = self.cols * (self.cell_diameter + self.spacing) - self.spacing
        pack_depth = self.rows * (self.cell_diameter + self.spacing) - self.spacing

        holder_length = pack_width + 2 * self.wall_thickness
        holder_width = pack_depth + 2 * self.wall_thickness

        holder = (
            cq.Workplane("XY")
            .box(holder_length, holder_width, self.holder_height, centered=False)
        )

        # Cell holes
        for i in range(self.rows):
            for j in range(self.cols):
                x = self.wall_thickness + j * (self.cell_diameter + self.spacing) + self.cell_diameter / 2
                y = self.wall_thickness + i * (self.cell_diameter + self.spacing) + self.cell_diameter / 2

                hole = (
                    cq.Workplane("XY")
                    .center(x, y)
                    .circle((self.cell_diameter / 2) + self.clearance)
                    .extrude(self.holder_height)
                )
                holder = holder.cut(hole)

        # Ribs between columns
        rib_thickness = 1.5
        for j in range(self.cols - 1):
            x = self.wall_thickness + (j + 1) * (self.cell_diameter + self.spacing)
            rib = (
                cq.Workplane("XY")
                .center(x, holder_width / 2)
                .rect(rib_thickness, holder_width)
                .extrude(self.holder_height)
            )
            holder = holder.union(rib)

        # Ribs between rows
        for i in range(self.rows - 1):
            y = self.wall_thickness + (i + 1) * (self.cell_diameter + self.spacing)
            rib = (
                cq.Workplane("XY")
                .center(holder_length / 2, y)
                .rect(holder_length, rib_thickness)
                .extrude(self.holder_height)
            )
            holder = holder.union(rib)

        # Mounting holes
        hole_offset = 8
        hole_diameter = 4
        for dx in [hole_offset, holder_length - hole_offset]:
            for dy in [hole_offset, holder_width - hole_offset]:
                screw = (
                    cq.Workplane("XY")
                    .center(dx, dy)
                    .circle(hole_diameter / 2)
                    .extrude(self.holder_height)
                )
                holder = holder.cut(screw)

        return holder

    # =========================================================
    # BUSBARS
    # =========================================================
    def make_busbars(self):
        busbars = None
        z_offset = self.holder_height + self.cell_height + self.terminal_height / 2

        for i in range(self.rows):
            row_length = self.cols * (self.cell_diameter + self.spacing) - self.spacing
            y = self.wall_thickness + i * (self.cell_diameter + self.spacing) + self.cell_diameter / 2

            bar = (
                cq.Workplane("XY")
                .center(self.wall_thickness + row_length / 2, y)
                .box(row_length, self.busbar_width, self.busbar_thickness)
            )

            # Weld holes
            for j in range(self.cols):
                x = self.wall_thickness + j * (self.cell_diameter + self.spacing) + self.cell_diameter / 2
                hole = (
                    cq.Workplane("XY")
                    .center(x, y)
                    .circle(self.terminal_diameter / 2.5)
                    .extrude(self.busbar_thickness + 0.2)
                )
                bar = bar.cut(hole)

            bar = bar.translate((0, 0, z_offset))

            busbars = bar if busbars is None else busbars.union(bar)

        return busbars

    # =========================================================
    # MAIN ASSEMBLY
    # =========================================================
    def assemble_pack(self):
        holder = self.make_cell_holder()
        assembly = holder

        # Add cells
        for i in range(self.rows):
            for j in range(self.cols):
                cell = self.make_cylindrical_cell()
                x = self.wall_thickness + j * (self.cell_diameter + self.spacing) + self.cell_diameter / 2
                y = self.wall_thickness + i * (self.cell_diameter + self.spacing) + self.cell_diameter / 2
                z = self.holder_height
                assembly = assembly.union(cell.translate((x, y, z)))

        # Add busbars
        busbars = self.make_busbars()
        assembly = assembly.union(busbars)

        return assembly

    # =========================================================
    # GENERATE + EXPORT STEP FILE
    # =========================================================
    def generate(self, filename="battery_pack.step"):
        """Creates the full CAD and exports STEP file."""
        print("filename:",filename)
        pack = self.assemble_pack()
        print("filename:",filename)
        filepath = os.path.join(self.output_dir, filename)
        print("filepath:",filepath)
        exporters.export(pack, filepath)
        return filepath



if __name__ == "__main__":
   
    cad_path="Cell3BYDFC468015Ah_cylindricalpack.step"
    CAD = CylindricalPackCAD(
        rows=16,
        cols=21,
        cell_diameter=46,
        cell_height=80,
    )
    print("cad_path:", cad_path)
    print(CAD.generate(cad_path))