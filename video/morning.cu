#define D __device__ __forceinline__

D float sat(float x){return fminf(1.f,fmaxf(x,0.f));}
D float sq(float a){return a*a;}
D float smooth(float a,float b,float x){float q=sat((x-a)/(b-a));return q*q*(3-2*q);}
D float mix(float a,float b,float x){return a+(b-a)*x;}
D float hash(unsigned int x){
 x^=x>>16;x*=0x7feb352du;x^=x>>15;x*=0x846ca68bu;x^=x>>16;
 return (float)x*2.32830644e-10f;
}
D float noise(float x,float y){
 int a=(int)floorf(x),b=(int)floorf(y);
 float u=smooth(0,1,x-a),v=smooth(0,1,y-b);
 unsigned int n=(unsigned int)a+1373u*(unsigned int)b;
 return mix(mix(hash(n),hash(n+1),u),mix(hash(n+1373),hash(n+1374),u),v);
}
D float3 rgb(float r,float g,float b){return make_float3(r,g,b);}
D float3 operator+(float3 a,float3 b){return rgb(a.x+b.x,a.y+b.y,a.z+b.z);}
D float3 operator*(float3 a,float s){return rgb(a.x*s,a.y*s,a.z*s);}
D float3 lerp(float3 a,float3 b,float x){return a*(1-x)+b*x;}
D float3 light(float3 c,float3 glow){
 return c+rgb((1-c.x/255)*glow.x,(1-c.y/255)*glow.y,(1-c.z/255)*glow.z);
}
D float3 lake(float3 c,float x,float y,float t,float night,float power){
 // Keep the grasses and shoreline out of the moving highlights.
 float h=y-718.f;
 float shore=1518-1.39f*(y-853)+11*sinf(y*.047f);
 float edge=shore+175.f*smooth(916,818,y);
 float mask=smooth(0,14,h)*smooth(edge+9,edge-29,x);
 if(mask<=0)return c;
 float depth=h/364.f,scale=1.f/(.20f+depth);
 float u=(x-1060.f)*scale*.012f,v=scale*37.f;
 float a=noise(u*.46f+.175f*t,v*.36f+.23f*t);
 float b=noise(u*.97f-.29f*t,v*.94f+.43f*t);
 float f=noise(u*1.82f+t*.31f+a,v*1.76f+t*.65f-b);
 float g=noise(u*3.43f-.51f*t,v*3.63f-.51f*t+a);
 float ripple=.22f*a+.33f*b+.29f*f+.16f*g;
 float crest=sin(10.4f*ripple+v*.65f+t*.80f+2.0f*b);
 float slope=.67f*(ripple-.5f)+.19f*crest+.23f*(g-.5f);
 float dx=x-1284.f;
 float gold=expf(-sq(dx/(66.f+142.f*depth)));
 float sheen=expf(-sq(dx/(200.f+155.f*depth)));
 float path=expf(-sq((dx+67*(b-.5f))/(29.f+68.f*depth)));
 float spec=smooth(.185f,.41f,slope)*(.35f+.65f*g);
 float shine=(path*.61f+gold*.40f)*smooth(-.08f,.28f,slope)*(.7f+.3f*a);
 float sparkle=spec*(.11f+sheen*.33f+gold*1.32f)+shine;
 float3 wave=c*(1.f+(.22f+.49f*sheen)*slope-.10f*gold);
 wave=light(wave,lerp(rgb(177,224,242),rgb(255,239,190),smooth(.02f,.35f,sheen))*
      fminf(.92f,sparkle*(.78f+.23f*power)*(1.f-.35f*night)));
 return lerp(c,wave,mask);
}
extern "C" __global__ void scene(const uchar4* art,const unsigned char* title,
    const float* spectrum,float4* img,float t,float power,float night,float textAlpha){
 int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;
 if(x>=W || y>=H)return;
 const int k=y*W+x;uchar4 src=art[k];
 float3 c=rgb(src.x,src.y,src.z);
 float sx=W==1080 ? (x*(941.f/1920)+816.f)*1920/1672 : x;
 float sy=y*(1080.f/H);
 float center=W==1080?540.f:537.f, cy=W==1080?365.f:234.f;
 float sun=expf(-sq((sx-1284.f)*.0075f)-sq((sy-604.f)*.009f));
 c=light(c,rgb(242,185,91)*(sun*(.135f+.068f*power+.057f*sinf(.175f*t))));
 if(sy<660){
   float n=noise(sx*.0031f-t*.024f,sy*.009f+t*.001f);
   float mist=noise(sx*.008f-t*.05f,sy*.018f+n);
   float air=smooth(.31f,.92f,n*.6f+mist*.4f)*smooth(650,462,sy);
   c=light(c,rgb(63,70,83)*(air*.37f));
 }
 if(sy>718)c=lake(c,sx,sy,t,0.f,power);
 float shade=expf(-sq((x-center)/443.f)-sq((y-cy)/(W==1080?360.f:287.f)));
 c=rgb(c.x*(1-.23f*shade),c.y*(1-.17f*shade),c.z*(1-.088f*shade));
 float dx=x-center,dy=fabsf(y-(W==1080?641.f:457.f));
 if(fabsf(dx)<189.f && dy<45.f){
    int bar=__float2int_rn(dx*.25f);
    float dist=fabsf(dx-4*bar);
    float cover=smooth(1.52f,.5f,dist)*smooth(spectrum[bar+47]+.7f,spectrum[bar+47]-.4f,dy);
    c=lerp(c,rgb(255,247,211),cover*.97f*textAlpha*smooth(188,143,fabsf(dx)));
 }
 if(x>=3 && y>=5 && title[k-4*W-2])c=lerp(c,rgb(21,77,116),title[k-4*W-2]*(.31f*textAlpha/255.f));
 if(title[k])c=lerp(c,rgb(255,253,240),title[k]*(textAlpha/255.f));
 img[k]=make_float4(c.x,c.y,c.z,0);
}

// Draw individual points of light or a pair of articulated gull wings.
// Each item uses one block, with analytic antialiasing at subpixel scales.
extern "C" __global__ void objects(float4* img,const float* items){
 const float *p=items+blockIdx.x*8;
 float r=p[2],a=p[3];int type=(int)p[4];
 if(a<.001f)return;
 int R=(int)ceilf(r*(type==2?1.4f:5.f)+2.f);
 int w=R*2+1;
 for(int q=threadIdx.x;q<w*w;q+=blockDim.x){
    int x=(int)p[0]+q%w-R,y=(int)p[1]+q/w-R;
    if(x<0||x>=W||y<0||y>=H)continue;
    float dx=x-p[0],dy=y-p[1];
    float4 *pixel=&img[y*W+x];
    if(type==2){
       float u=(dx*p[6]+dy*p[7])/r,v=(-dx*p[7]+dy*p[6])/r;
       float l=fabsf(u);
       float flap=p[5];
       float line=flap*l*.66f-.145f*sinf(3.14159f*l)-.042f*l;
       float width=(.019f+.082f*(1-l))*r;
       float cover=smooth(width+.78f,width-.45f,fabsf(v-line)*r)*smooth(1,.86f,l);
       cover=fmaxf(cover,.95f*smooth(1.22f,.5f,sqrtf(sq((u+.02f)*4.3f)+sq((v-.025f)*10.f))));
       float k=cover*a;
       pixel->x=mix(pixel->x,28,k);pixel->y=mix(pixel->y,42,k);pixel->z=mix(pixel->z,57,k);
    }else{
       float d=(dx*dx+dy*dy)/(r*r);
       float halo=expf(-d*.16f);
       float core=expf(-d*1.4f);
       float k=(.15f*halo+.92f*core)*a;
       if(type==1)k+=.25f*a*expf(-fabsf(dx*dy)*4.f)*halo;
       float3 col=type==1?rgb(187,213,255):rgb(255,198,87);
       atomicAdd(&pixel->x,k*col.x);
       atomicAdd(&pixel->y,k*col.y);
       atomicAdd(&pixel->z,k*col.z);
    }
 }
}
D unsigned char byte(float a){return (unsigned char)fmaxf(0,fminf(255,a+.5f));}
extern "C" __global__ void encode(const float4* img,unsigned char* out,float fade){
 int x=2*(blockIdx.x*blockDim.x+threadIdx.x), y=2*(blockIdx.y*blockDim.y+threadIdx.y);
 if(x>=W || y>=H)return;
 float u=0,v=0;
 for(int j=0;j<4;j++){
    int k=(y+j/2)*W+x+j%2;
    float4 c=img[k];float r=fminf(c.x,255)*fade,g=fminf(c.y,255)*fade,b=fminf(c.z,255)*fade;
    float Y=.2126f*r+.7152f*g+.0722f*b;
    out[k]=byte(16.f+.858824f*Y+(hash(k)-.5f)*.67f*fade);
    u+=b-Y;v+=r-Y;
 }
 int i=W*H+y/2*W+x;
 out[i]=byte(128+u*.118352f);
 out[i+1]=byte(128+v*.139429f);
}
