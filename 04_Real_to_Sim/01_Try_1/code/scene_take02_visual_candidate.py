"""Measured workspace with a movable workpiece."""

import math


def spawn_workspace(sim_utils, *, left_cm, forward_cm, bowl_depth_cm):
    """Place the measured scene on the tabletop at z=0."""
    import omni.usd
    from pxr import Gf, UsdGeom, UsdPhysics
    from isaaclab.assets import RigidObject, RigidObjectCfg

    stage = omni.usd.get_context().get_stage()

    def cuboid(path, size, position, color):
        cfg = sim_utils.CuboidCfg(
            size=size,
            visual_material=sim_utils.PreviewSurfaceCfg(diffuse_color=color),
            collision_props=sim_utils.CollisionPropertiesCfg(),
        )
        cfg.func(path, cfg, translation=position)

    # From behind the arm, forward is -Y and right is -X.
    cuboid("/World/Table", (0.65, 0.65, 0.025), (0.0, -0.12, -0.0125),
           (0.47, 0.47, 0.47))
    yaw = math.radians(-35.0)  # Image-alignment hypothesis; requires new grasp validation.
    mass_cfg = getattr(sim_utils, "MassCfg", None) or sim_utils.MassPropertiesCfg
    workpiece = RigidObject(RigidObjectCfg(
        prim_path="/World/Workpiece",
        spawn=sim_utils.CuboidCfg(
            size=(0.044, 0.087, 0.025),
            rigid_props=sim_utils.RigidBodyPropertiesCfg(),
            mass_props=mass_cfg(mass=0.03),
            collision_props=sim_utils.CollisionPropertiesCfg(),
            visual_material=sim_utils.PreviewSurfaceCfg(diffuse_color=(0.88, 0.75, 0.25)),
        ),
        init_state=RigidObjectCfg.InitialStateCfg(
            pos=(left_cm / 100, -forward_cm / 100, 0.0125),
            # Current runtime uses quaternion order (x, y, z, w).
            rot=(0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2)),
        ),
    ))

    cx, cy = 0.12, -0.22
    radius, outer_radius, depth = 0.085, 0.087, bowl_depth_cm / 100
    bottom_radius = 0.052
    wall = outer_radius - radius
    floor = 0.003
    red = (0.10, 0.006, 0.009)  # Visual matching candidate; not a measured reflectance.
    cfg = sim_utils.CylinderCfg(
        radius=bottom_radius + wall,
        height=floor,
        visual_material=sim_utils.PreviewSurfaceCfg(diffuse_color=red),
        collision_props=sim_utils.CollisionPropertiesCfg(),
    )
    cfg.func("/World/BowlBase", cfg, translation=(cx, cy, floor / 2))
    segments = 64
    profile = []
    for index in range(17):
        angle = (math.pi / 2) * index / 16
        r = bottom_radius + (radius - bottom_radius) * math.sin(angle)
        z = floor + depth * (1 - math.cos(angle))
        profile.append((r, z))
    rings = [(r + wall, z) for r, z in profile] + list(reversed(profile))
    angles = [2 * math.pi * index / segments for index in range(segments)]
    points = [
        Gf.Vec3f(cx + r * math.cos(angle), cy + r * math.sin(angle), z)
        for r, z in rings
        for angle in angles
    ]
    indices = []
    for ring in range(len(rings)):
        current = ring * segments
        adjacent = ((ring + 1) % len(rings)) * segments
        for index in range(segments):
            following = (index + 1) % segments
            indices.extend((current + index, current + following,
                            adjacent + following, adjacent + index))
    mesh = UsdGeom.Mesh.Define(stage, "/World/BowlWall")
    mesh.CreatePointsAttr(points)
    mesh.CreateFaceVertexCountsAttr([4] * (len(indices) // 4))
    mesh.CreateFaceVertexIndicesAttr(indices)
    mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
    mesh.CreateDisplayColorAttr([Gf.Vec3f(*red)])
    UsdPhysics.CollisionAPI.Apply(mesh.GetPrim())
    UsdPhysics.MeshCollisionAPI.Apply(mesh.GetPrim()).CreateApproximationAttr("none")
    return workpiece
