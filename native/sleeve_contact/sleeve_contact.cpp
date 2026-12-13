#include <algorithm>
#include <array>
#include <cmath>
#include <godot_cpp/classes/physics_server3d.hpp>
#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/godot.hpp>
#include <limits>
#include <vector>

using namespace godot;
using Face = std::array<int, 3>;

struct SurfacePlane
{
    Vector3 normal;
    float offset;
};
struct Hull
{
    std::vector<SurfacePlane> planes;
    std::vector<Vector3> corners;
    Vector3 lo, hi;
    std::vector<int> separating;
};
struct Yarn
{
    int a, b;
    float length;
};

// Clip a triangle against the convex limb. This also detects a face crossing
// the limb with every material particle outside it.
static bool intersects(const Face &f, const std::vector<Vector3> &p, const Hull &h, int &last_plane,
                       Vector3 &normal, float &depth)
{
    const Vector3 a = p[f[0]], b = p[f[1]], c = p[f[2]];
    const Vector3 lo = a.min(b).min(c), hi = a.max(b).max(c);
    for (int axis = 0; axis < 3; ++axis)
    {
        if (hi[axis] <= h.lo[axis] || lo[axis] >= h.hi[axis])
        {
            return false;
        }
    }
    const auto &last = h.planes[last_plane];
    if (last.normal.dot(a) >= last.offset && last.normal.dot(b) >= last.offset &&
        last.normal.dot(c) >= last.offset)
    {
        return false;
    }
    depth = std::numeric_limits<float>::max();
    for (const auto &plane : h.planes)
    {
        float minimum = std::min({plane.normal.dot(a), plane.normal.dot(b), plane.normal.dot(c)});
        float travel = plane.offset - minimum;
        if (travel <= 0)
        {
            last_plane = int(&plane - h.planes.data());
            return false;
        }
        if (travel < depth)
        {
            normal = plane.normal;
            depth = travel;
        }
    }
    Vector3 n = (c - a).cross(b - a);
    if (n.length_squared() < 1.e-18f)
    {
        return false;
    }
    n.normalize();
    const float d = n.dot(a);
    float lower = 1.e20f, upper = -1.e20f;
    for (const Vector3 &v : h.corners)
    {
        float projection = n.dot(v) - d;
        lower = std::min(lower, projection);
        upper = std::max(upper, projection);
    }
    if (upper <= 0 || lower >= 0)
    {
        return false;
    }
    if (upper < depth)
    {
        depth = upper;
        normal = n;
    }
    if (-lower < depth)
    {
        depth = -lower;
        normal = -n;
    }

    // Only the near-contact candidates reach polygon clipping.
    thread_local std::vector<Vector3> polygon, output;
    polygon.assign({a, b, c});
    for (const auto &plane : h.planes)
    {
        output.clear();
        Vector3 prev = polygon.back();
        float last = plane.normal.dot(prev) - plane.offset;
        for (const Vector3 &next : polygon)
        {
            float now = plane.normal.dot(next) - plane.offset;
            if ((last < 0) != (now < 0))
            {
                output.push_back(prev.lerp(next, last / (last - now)));
            }
            if (now < 0)
            {
                output.push_back(next);
            }
            prev = next;
            last = now;
        }
        if (output.empty())
        {
            return false;
        }
        polygon.swap(output);
    }
    return true;
}

class SleeveContactSolver : public RefCounted
{
    GDCLASS(SleeveContactSolver, RefCounted)
    int pins = 0;
    RID body;
    std::vector<Yarn> yarns;
    std::vector<Face> faces;
    std::vector<Hull> hulls;
    std::vector<Vector3> points, original, local;
    std::vector<Transform3D> last_transforms;
    float residual = 0;
    int violations = 0;

  protected:
    static void _bind_methods()
    {
        ClassDB::bind_method(
            D_METHOD("configure", "body", "rest", "around", "triangles", "hull_points", "hull_indices"),
            &SleeveContactSolver::configure);
        ClassDB::bind_method(D_METHOD("solve", "transforms"), &SleeveContactSolver::solve);
        ClassDB::bind_method(D_METHOD("covers", "point"), &SleeveContactSolver::covers);
        ClassDB::bind_method(D_METHOD("get_residual"), &SleeveContactSolver::get_residual);
        ClassDB::bind_method(D_METHOD("get_violations"), &SleeveContactSolver::get_violations);
    }

  public:
    void configure(RID rid, const PackedVector3Array &rest, int around, const PackedInt32Array &triangles,
                   const Array &vertices, const Array &indices)
    {
        body = rid;
        pins = around;
        points.resize(rest.size());
        original.resize(rest.size());
        local.resize(rest.size());
        for (int i = 0; i < triangles.size(); i += 3)
        {
            faces.push_back({triangles[i], triangles[i + 1], triangles[i + 2]});
        }
        for (int i = 0; i < rest.size(); ++i)
        {
            int next = i - i % pins + (i + 1) % pins;
            auto link = [&](int j) { yarns.push_back({i, j, rest[i].distance_to(rest[j]) * 1.12f}); };
            link(next);
            if (i + pins < rest.size())
            {
                link(i + pins);
                link(next + pins);
            }
        }
        for (int k = 0; k < vertices.size(); ++k)
        {
            PackedVector3Array v = vertices[k];
            PackedInt32Array ix = indices[k];
            Hull h;
            Vector3 center;
            h.lo = h.hi = v[0];
            for (int i = 0; i < v.size(); ++i)
            {
                h.corners.push_back(v[i]);
                h.lo = h.lo.min(v[i]);
                h.hi = h.hi.max(v[i]);
                center += v[i];
            }
            center /= float(v.size());
            for (int i = 0; i < ix.size(); i += 3)
            {
                Vector3 a = v[ix[i]], n = (v[ix[i + 1]] - a).cross(v[ix[i + 2]] - a).normalized();
                if (n.dot(center - a) > 0)
                {
                    n = -n;
                }
                float offset = n.dot(a);
                bool duplicate = std::any_of(
                    h.planes.begin(), h.planes.end(), [&](auto &plane)
                    { return plane.normal.dot(n) > .999999f && std::abs(plane.offset - offset) < .00001f; });
                if (!duplicate)
                {
                    h.planes.push_back({n, offset});
                }
            }
            h.separating.resize(faces.size());
            hulls.push_back(std::move(h));
        }
    }

    // Independent orthographic visibility query, including the near surface of skin.
    bool covers(const Vector3 &point) const
    {
        float skin = 0;
        for (int k = 0; k < int(hulls.size()); ++k)
        {
            const Vector3 p = last_transforms[k].xform(point);
            float near_z = 1.e10f, far_z = -1.e10f;
            for (const auto &plane : hulls[k].planes)
            {
                float d = plane.offset - plane.normal.dot(p);
                if (plane.normal.z > 1.e-7f)
                {
                    near_z = std::min(near_z, d / plane.normal.z);
                }
                else if (plane.normal.z < -1.e-7f)
                {
                    far_z = std::max(far_z, d / plane.normal.z);
                }
                else if (d < 0)
                {
                    near_z = -1.e10f;
                    break;
                }
            }
            if (near_z >= far_z)
            {
                skin = std::max(skin, near_z);
            }
        }
        for (const auto &f : faces)
        {
            auto a = points[f[0]], u = points[f[1]] - a, v = points[f[2]] - a, d = point - a;
            float det = u.x * v.y - u.y * v.x;
            if (std::abs(det) < 1.e-10f)
            {
                continue;
            }
            float b = (d.x * v.y - d.y * v.x) / det, c = (u.x * d.y - u.y * d.x) / det;
            if (b >= 0 && c >= 0 && b + c <= 1 && a.z + b * u.z + c * v.z >= skin - .0015f)
            {
                return true;
            }
        }
        return false;
    }

    void solve(const Array &transforms)
    {
        last_transforms.resize(hulls.size());
        for (int k = 0; k < int(hulls.size()); ++k)
        {
            last_transforms[k] = Transform3D(transforms[k]).affine_inverse();
        }
        auto *server = PhysicsServer3D::get_singleton();
        for (int i = 0; i < int(points.size()); ++i)
        {
            original[i] = points[i] = server->soft_body_get_point_global_position(body, i);
        }
        residual = 0;
        violations = 0;
        for (int pass = 0; pass < 9; ++pass)
        {
            if (pass < 3)
            {
                for (auto &edge : yarns)
                {
                    Vector3 delta = points[edge.b] - points[edge.a];
                    float sq = delta.length_squared();
                    if (sq <= edge.length * edge.length || (edge.a < pins && edge.b < pins))
                    {
                        continue;
                    }
                    Vector3 push = delta * (1.f - edge.length / std::sqrt(sq));
                    if (edge.a >= pins && edge.b >= pins)
                    {
                        push *= .5f;
                    }
                    if (edge.a >= pins)
                    {
                        points[edge.a] += push;
                    }
                    if (edge.b >= pins)
                    {
                        points[edge.b] -= push;
                    }
                }
            }
            float peak = 0;
            int count = 0;
            const bool audit = pass == 8;
            for (int k = 0; k < int(hulls.size()); ++k)
            {
                const Transform3D xf = transforms[k], inverse = xf.affine_inverse();
                for (int i = 0; i < int(points.size()); ++i)
                {
                    local[i] = inverse.xform(points[i]);
                }
                for (auto &f : faces)
                {
                    Vector3 normal;
                    float depth;
                    if (!intersects(f, local, hulls[k], hulls[k].separating[&f - faces.data()], normal,
                                    depth))
                    {
                        continue;
                    }
                    peak = std::max(peak, depth);
                    if (depth > .0005f)
                    {
                        ++count;
                    }
                    if (!audit)
                    {
                        Vector3 push = normal * (depth + .00045f);
                        Vector3 world_push = xf.basis.xform(push);
                        for (int i : f)
                        {
                            if (i >= pins)
                            {
                                points[i] += world_push;
                                local[i] += push;
                            }
                        }
                    }
                }
            }
            residual = peak;
            violations = count;
            if (pass >= 2 && peak == 0)
            {
                break;
            }
        }
        for (int i = pins; i < int(points.size()); ++i)
        {
            if (points[i] != original[i])
            {
                server->soft_body_move_point(body, i, points[i]);
            }
        }
    }
    double get_residual() const
    {
        return residual;
    }
    int get_violations() const
    {
        return violations;
    }
};

static void initialize(ModuleInitializationLevel level)
{
    if (level == MODULE_INITIALIZATION_LEVEL_SCENE)
    {
        GDREGISTER_CLASS(SleeveContactSolver);
    }
}
static void terminate(ModuleInitializationLevel)
{
}
extern "C" GDExtensionBool GDE_EXPORT sleeve_contact_init(GDExtensionInterfaceGetProcAddress api,
                                                          GDExtensionClassLibraryPtr library,
                                                          GDExtensionInitialization *initialization)
{
    GDExtensionBinding::InitObject init(api, library, initialization);
    init.register_initializer(initialize);
    init.register_terminator(terminate);
    init.set_minimum_library_initialization_level(MODULE_INITIALIZATION_LEVEL_SCENE);
    return init.init();
}