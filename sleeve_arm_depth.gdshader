shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
varying float skin_z;
void vertex() { skin_z=(MODEL_MATRIX*vec4(VERTEX,1.0)).z; }
void fragment() { ALBEDO=vec3(clamp(skin_z/0.125,0.0,1.0)); }
