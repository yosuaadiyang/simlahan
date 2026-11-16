#include <metal_stdlib>
using namespace metal;
struct Vertex { float4 position [[position]]; float2 point; };
struct Camera { float yaw; float pitch; float tangent; float aspect; };
vertex Vertex panoramaVertex(uint id [[vertex_id]]) {
    const float2 positions[] = {float2(-1,-1),float2(1,-1),float2(-1,1),float2(1,1)};
    Vertex v; v.position=float4(positions[id],0,1); v.point=positions[id]; return v;
}
fragment float4 panoramaFragment(Vertex input [[stage_in]], constant Camera &c [[buffer(0)]],
                                 texture2d<float> image [[texture(0)]]) {
    float3 ray=normalize(float3(input.point.x*c.aspect*c.tangent,input.point.y*c.tangent,-1));
    float cp=cos(c.pitch),sp=sin(c.pitch);
    float3 p=float3(ray.x,cp*ray.y-sp*ray.z,sp*ray.y+cp*ray.z);
    float cy=cos(c.yaw),sy=sin(c.yaw);
    float3 d=float3(cy*p.x-sy*p.z,p.y,sy*p.x+cy*p.z);
    float2 uv=float2(atan2(d.x,-d.z)/6.28318530718+0.5,acos(clamp(d.y,-1.0,1.0))/3.14159265359);
    constexpr sampler sampling(address::clamp_to_edge,filter::linear);
    return image.sample(sampling,uv);
}
