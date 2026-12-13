shader_type canvas_item;
uniform vec2 origin;
uniform float slope;
uniform float elbow_x;
void fragment() {
	vec2 p=UV/TEXTURE_PIXEL_SIZE+origin;
	if(p.y-slope*(p.x-elbow_x)>581.0) discard;
}
