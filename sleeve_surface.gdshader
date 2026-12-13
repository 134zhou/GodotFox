shader_type spatial;
render_mode unshaded,cull_disabled,shadows_disabled;
uniform bool near_pass;
uniform sampler2D arm_depth : filter_nearest, repeat_disable;
uniform sampler2D silk : source_color, filter_linear;
varying float cloth_z;
void vertex(){cloth_z=VERTEX.z;}
void fragment(){
	vec4 skin=texture(arm_depth,SCREEN_UV);
	float front_depth=skin.a>0.5 ? skin.r*0.125-0.0015 : 0.0;
	if ((cloth_z>=front_depth)!=near_pass) discard;
	vec4 dye=texture(silk,UV);
	
	vec3 n=NORMAL;
	float hem=smoothstep(0.84,0.99,COLOR.r);
	float shade=.97-.075*abs(n.x);
	vec3 lining=mix(dye.rgb*.83,vec3(.24,.055,.065),hem*.9);
	ALBEDO=(FRONT_FACING?dye.rgb:lining)*shade;
}
