shader_type canvas_item;
uniform sampler2D opening : filter_linear, repeat_disable;
uniform sampler2D lid_profile : filter_linear, repeat_disable;
uniform float openness = 1.0;
uniform bool iris = true;
uniform vec2 relative_offset;
uniform vec2 relative_scale;
void fragment() {
    vec2 uv = relative_offset + UV * relative_scale;
    float inside = step(0.0,uv.x)*step(uv.x,1.0)*step(0.0,uv.y)*step(uv.y,1.0);
    if (iris) {
        COLOR.a *= texture(opening,uv).a * inside;
    }
    if (openness < 1.0) {
        vec2 edges = texture(lid_profile, vec2(uv.x, 0.5)).rg;
        float t = clamp(2.0*uv.x-1.0,-1.22,1.22);
        float closed = .77-.23*t*t;
        float lid = mix(closed, edges.x, openness);
        float lower = mix(closed, edges.y, smoothstep(0.0,0.32,openness));
        float feather = 0.5 * fwidth(uv.y);
        COLOR.a *= smoothstep(lid-feather, lid+feather, uv.y) * (1.0-smoothstep(lower-feather, lower+feather, uv.y));
    }
}
