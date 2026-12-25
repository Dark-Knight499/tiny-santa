// Offline path tracer for the "real" look. Build tool only: it is not shipped to users.
// g++ -O3 -march=native -ffast-math -fopenmp scripts/render_real.cpp -o /tmp/rr && /tmp/rr <scene> <w> <h> <spp> <out>
// Writes float32: base RGB (moon, sky), light RGB (lamps, fire, aurora), kind+depth, normal; then bulb positions as text.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <vector>
#include <string>
#include <algorithm>
using namespace std;
typedef float F;
struct V{F x,y,z;V(F a=0,F b=0,F c=0):x(a),y(b),z(c){}};
static V operator+(V a,V b){return V(a.x+b.x,a.y+b.y,a.z+b.z);} static V operator-(V a,V b){return V(a.x-b.x,a.y-b.y,a.z-b.z);}
static V operator*(V a,F k){return V(a.x*k,a.y*k,a.z*k);} static V operator*(V a,V b){return V(a.x*b.x,a.y*b.y,a.z*b.z);}
static F dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;} static F len(V a){return sqrtf(dot(a,a));} static V nrm(V a){return a*(1/len(a));}
static V cross(V a,V b){return V(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);}
static V mix(V a,V b,F t){return a*(1-t)+b*t;} static F mixf(F a,F b,F t){return a*(1-t)+b*t;}
static F cl(F x,F a=0,F b=1){return x<a?a:x>b?b:x;} static F ss(F a,F b,F x){x=cl((x-a)/(b-a));return x*x*(3-2*x);}
static F fr(F x){return x-floorf(x);}
static V rgb(int c){auto f=[](int v){return powf(v/255.f,2.2f);};return V(f(c>>16),f(c>>8&255),f(c&255));}
struct Rng{uint32_t s;F operator()(){s^=s<<13;s^=s>>17;s^=s<<5;return (s>>8)/16777216.f;}};
static F h3(int x,int y,int z){uint32_t n=x*374761393u+y*668265263u+z*2147483647u;n=(n^(n>>13))*1274126177u;return ((n^(n>>16))&0xffffff)/16777215.f;}
static F noise(V p){int X=floorf(p.x),Y=floorf(p.y),Z=floorf(p.z);F x=p.x-X,y=p.y-Y,z=p.z-Z;x=x*x*(3-2*x);y=y*y*(3-2*y);z=z*z*(3-2*z);
 auto L=[](F a,F b,F t){return a+(b-a)*t;};
 return L(L(L(h3(X,Y,Z),h3(X+1,Y,Z),x),L(h3(X,Y+1,Z),h3(X+1,Y+1,Z),x),y),L(L(h3(X,Y,Z+1),h3(X+1,Y,Z+1),x),L(h3(X,Y+1,Z+1),h3(X+1,Y+1,Z+1),x),y),z);}
static F fbm(V p,int o){F a=.5,s=0;for(int i=0;i<o;i++){s+=a*noise(p);p=p*2.03f+V(17,3,9);a*=.5;}return s;}
// primitives
static F box(V p,V b,F r=0){V q(fabsf(p.x)-b.x+r,fabsf(p.y)-b.y+r,fabsf(p.z)-b.z+r);return len(V(max(q.x,0.f),max(q.y,0.f),max(q.z,0.f)))+min(max(q.x,max(q.y,q.z)),0.f)-r;}
static F cap(V p,V a,V b,F r1,F r2){V pa=p-a,ba=b-a;F h=cl(dot(pa,ba)/dot(ba,ba));return len(pa-ba*h)-mixf(r1,r2,h);}
static F ell(V p,V r){F k=len(V(p.x/r.x,p.y/r.y,p.z/r.z));return (k-1)*min(r.x,min(r.y,r.z));}
static F tor(V p,F R,F r){F q=sqrtf(p.x*p.x+p.z*p.z)-R;return sqrtf(q*q+p.y*p.y)-r;}
static F cyl(V p,F r,F h){F a=sqrtf(p.x*p.x+p.z*p.z)-r,b=fabsf(p.y)-h;return min(max(a,b),0.f)+len(V(max(a,0.f),max(b,0.f),0));}
static F smin(F a,F b,F k){F h=max(k-fabsf(a-b),0.f)/k;return min(a,b)-h*h*k*.25f;}
static V rotY(V p,F a){F c=cosf(a),s=sinf(a);return V(c*p.x-s*p.z,p.y,s*p.x+c*p.z);}
enum{SNOW,NEEDLE,LOG,WIN,WOOD,BRICK,ORN,GIFT,RIB,CARROT,BLACK,ICE,WALL,FLOOR,RED,WHITE,BULB,STAR,DEER,WAX,FLAME,GARL,SKIN,GOLD,LEATHER,RUG,NIGHT,STONE,BARK,SACK};
struct H{F d;int m;int k;};
static inline void U(H&h,F d,int m,int k=0){if(d<h.d){h.d=d;h.m=m;h.k=k;}}
struct T{F x,z,H,R;int s;}; struct Cab{F x,z,a,s;}; struct L{V p,c;V n;F r;}; struct O{V p;F r;int k;};
static int SC;static vector<T> trees;static vector<Cab> cabs;static vector<L> lights;static vector<O> orns,bulbs;
static T big; static int phase;
static F ground(F x,F z){
 if(SC==0){F h=.9f*(fbm(V(x*.09f,1,z*.09f),4)-.5f)*2+.02f*fbm(V(x*2,0,z*2),2); h+=ss(6,40,z)*2.2f; if(z>48){F m=1-fabsf(2*fbm(V(x*.016f+3,5,z*.016f),5)-1);h+=ss(48,130,z)*(m*m*30+4*fbm(V(x*.1f,0,z*.1f),3));}return h;}
 if(SC==1)return .5f*(fbm(V(x*.16f,1,z*.16f),4)-.5f)+.015f*fbm(V(x*3,0,z*3),2)+ss(8,40,z)*3;
 F s=0; // lake
 F shore=ss(24,34,z+4*sinf(x*.07f))*1.6f+ss(5.5f,2.5f,z+1.2f*sinf(x*.3f))*.55f*(0.7f+.6f*fbm(V(x*.4f,2,z*.4f),3));
 s=-.25f+shore*1.1f+.1f*fbm(V(x*.5f,1,z*.5f),3)*cl(shore*3); if(z>50){F m=1-fabsf(2*fbm(V(x*.013f+8,5,z*.013f),5)-1);s+=ss(50,140,z)*(m*m*40);}
 return s;}
static F spruce(V p,F Ht,F R,int sd,int&m){
 F r=sqrtf(p.x*p.x+p.z*p.z),y=p.y/Ht; F a=atan2f(p.z,p.x);
 F N=5+Ht*1.1f,t=(1-y)*N+.35f*sinf(a*3+sd)+.2f*sinf(a*7+sd*2);F ti=floorf(t),f=t-ti;
 F env=R*powf(cl(1-y)+.004f,.92f);
 F br=.80f+.20f*cosf(a*(5+((int)ti*3+sd)%4)+ti*2.4f+sd);
 F rad=env*(.50f+.50f*f)*br; rad+=(noise(p*(26/Ht)+V(sd,0,0))-.5f)*.055f*Ht*.6f*cl((1-y)*4)+(noise(p*14.f)-.5f)*.05f;
 F d=(r-rad)*.42f; d=max(d,max(p.y-Ht,(.07f*Ht-p.y)*.8f));
 F tr=max(r-.022f*Ht,fabsf(p.y-.05f*Ht)-.07f*Ht); m=NEEDLE; if(tr<d){d=tr;m=BARK;} return d;}
static void cabin(H&h,V p,int id){ // 4.4 x 3.2 footprint
 F b=box(p-V(0,1.9f,0),V(3.4f,3.6f,2.8f)); if(b>h.d)return; if(b>1.2f){U(h,b+.3f,LOG);return;}
 F bump=.05f*fabsf(sinf(p.y*3.14159f/.28f)); F w=box(p-V(0,1.2f,0),V(2.2f,1.35f,1.6f))-bump+.03f;
 F gab=max(max(fabsf(p.x)-2.2f,(p.y-2.1f)+(fabsf(p.z))*.85f-1.80f),max(1.0f-p.y,fabsf(p.z)-1.6f))*.75f; w=min(w,gab-bump*.5f);
 U(h,w*.8f,LOG);
 F sl=(p.y-3.96f+fabsf(p.z)*.85f)*.762f; F edge=max(fabsf(p.x)-2.65f,fabsf(p.z)-2.15f);
 U(h,max(fabsf(sl)-.05f,edge)*.9f,WOOD);
 F sn=.17f+.12f*fbm(V(p.x*1.3f+id*7,0,p.z*1.3f),3); F q=max(fabsf(sl-.05f-sn*.5f)-sn*.5f+.06f,edge-.02f); U(h,(q-.06f)*.8f,SNOW);
 U(h,box(p-V(1.2f,3.95f,.5f),V(.28f,.9f,.28f)),STONE);U(h,box(p-V(1.2f,4.92f,.5f),V(.34f,.09f,.34f),.07f),SNOW);
 for(int s=-1;s<=1;s+=2){V c=p-V(s*1.35f,1.15f,-1.66f);U(h,box(c,V(.40f,.40f,.03f)),WIN);U(h,min(box(c-V(0,0,-.05f),V(.03f,.42f,.03f)),box(c-V(0,0,-.05f),V(.42f,.03f,.03f))),WOOD);
  F fr_=max(box(c,V(.48f,.48f,.08f)),-box(c,V(.40f,.40f,.5f)));U(h,fr_,WOOD);U(h,box(c-V(0,-.5f,-.08f),V(.5f,.05f,.12f),.04f),SNOW);}
 U(h,box(p-V(0,.75f,-1.66f),V(.38f,.75f,.05f)),WOOD);U(h,tor(V(p.x,p.z+1.75f,p.y-1.05f),.17f,.055f),GARL);
 V e=p-V(2.21f,1.15f,0);U(h,box(e,V(.03f,.42f,.45f)),WIN);U(h,min(box(e-V(.05f,0,0),V(.03f,.03f,.46f)),box(e-V(.05f,0,0),V(.03f,.43f,.03f))),WOOD);}
static void deer(H&h,V p,int ph,bool nose){ // faces +x, ~1.5 long
 F b=len(p-V(.1f,1,0))-1.6f;if(b>h.d)return;if(b>.6f){U(h,b+.2f,DEER);return;}
 F d=ell(p-V(0,.98f,0),V(.52f,.26f,.2f)); d=smin(d,cap(p,V(.38f,1.08f,0),V(.68f,1.5f,0),.17f,.10f),.12f);
 F hd=cap(p,V(.70f,1.58f,0),V(.98f,1.47f,0),.105f,.06f); d=smin(d,hd,.06f);
 V q=V(p.x,p.y,fabsf(p.z)); d=smin(d,cap(q,V(.64f,1.66f,.07f),V(.55f,1.74f,.17f),.04f,.015f),.03f);
 F A[4]={.30f,-.30f,-.30f,.30f};
 for(int i=0;i<4;i++){F fx=i<2?.36f:-.36f,z=(i%2?-.1f:.1f);V a(fx,.88f,z);F sw=ph<0?0:(ph?1:-1)*(i<2?1:-1)*(i%2?.75f:1.f)*.42f;V k=a+V(sw*.8f,-.42f,0),f=ph<0?V(fx+.02f,0,z):k+V(sw*.9f-(.12f),-.36f,0);
  d=smin(d,cap(p,a,k,.075f,.042f),.06f);d=smin(d,cap(p,k,f,.04f,.028f),.02f);}
 d=smin(d,ell(p-V(-.55f,1.08f,0),V(.08f,.1f,.05f)),.05f); U(h,d,DEER);
 V a0(.66f,1.68f,.05f),a1(.50f,1.98f,.22f),a2(.66f,2.22f,.30f);
 F an=min(cap(q,a0,a1,.022f,.018f),cap(q,a1,a2,.018f,.01f));an=min(an,cap(q,a1,V(.36f,2.16f,.3f),.016f,.008f));an=min(an,cap(q,(a0+a1)*.5f,V(.76f,1.96f,.2f),.015f,.008f));U(h,an,BARK);
 U(h,len(q-V(.82f,1.58f,.085f))-.018f,BLACK);U(h,len(p-V(1.04f,1.465f,0))-.042f,nose?BULB:BLACK,nose?0:0);
 if(ph>=0||1)U(h,tor(rotY(V(p.x-.5f,p.y-1.24f,p.z),0)+V(0,0,0),.155f,.03f),RED);}
static void santa(H&h,V p,bool sit){
 F b=len(p-V(0,1,0))-1.5f;if(b>h.d)return;if(b>.6f){U(h,b+.2f,RED);return;}
 F c=ell(p-V(0,.95f,0),V(.40f,.52f,.36f)); c=smin(c,ell(p-V(0,1.28f,0),V(.33f,.26f,.25f)),.12f);
 V q(fabsf(p.x),p.y,p.z);
 if(!sit){U(h,cap(q,V(.17f,.45f,0),V(.17f,.16f,0),.15f,.13f),RED);U(h,smin(cap(q,V(.17f,.30f,0),V(.17f,.08f,0),.135f,.12f),ell(q-V(.17f,.09f,-.12f),V(.12f,.1f,.2f)),.05f),BLACK);}
 V sl(-.30f,1.32f,0),el(-.60f,1.12f,-.05f),hl(-.52f,.86f,-.22f); V sr(.30f,1.34f,0),er(.62f,1.38f,-.08f),hr(.72f,1.74f,-.12f);
 if(sit){hl=V(-.3f,1.0f,-.5f);er=V(.5f,1.1f,-.2f);hr=V(.25f,1.05f,-.5f);}
 c=smin(c,min(cap(p,sl,el,.14f,.12f),cap(p,el,hl,.12f,.10f)),.06f);c=smin(c,min(cap(p,sr,er,.14f,.12f),cap(p,er,hr,.12f,.10f)),.06f);
 c+=.012f*(noise(p*9.f)-.5f);U(h,c,RED);
 auto cuff=[&](V a,V e){V d=nrm(e-a);U(h,cap(p,e-d*.03f,e+d*.05f,.125f,.125f)+.012f*noise(p*40.f),WHITE);U(h,len(p-(e+d*.17f))-.10f,BLACK);};cuff(el,hl);cuff(er,hr);
 F y=p.y-.92f;F band=fabsf(y)-.055f;U(h,max(ell(p-V(0,.95f,0),V(.42f,.54f,.38f)),band),BLACK);U(h,box(p-V(0,.92f,-.38f),V(.08f,.075f,.03f),.02f),GOLD);
 U(h,max(ell(p-V(0,.95f,0),V(.44f,.56f,.40f))+.02f*noise(p*30.f),fabsf(p.y-.56f)-.07f),WHITE);
 U(h,max(fabsf(p.x)-.05f,max(ell(p-V(0,.95f,0),V(.42f,.54f,.38f)),max(p.z,.6f-p.y))),WHITE);
 U(h,len(p-V(0,1.64f,-.02f))-.21f,SKIN);U(h,len(p-V(0,1.63f,-.24f))-.042f,SKIN,1);U(h,len(q-V(.075f,1.69f,-.205f))-.022f,BLACK);
 F bd=ell(p-V(0,1.46f,-.13f),V(.23f,.27f,.15f));bd=smin(bd,ell(q-V(.09f,1.575f,-.22f),V(.10f,.04f,.05f)),.03f);bd+=.03f*(noise(V(p.x*22,p.y*7,p.z*22))-.5f);bd=max(bd,p.y-1.63f);U(h,bd*.8f,WHITE);
 U(h,tor(p-V(0,1.77f,0),.18f,.062f)+.015f*noise(p*40.f),WHITE);F hy=cl((p.y-1.77f)/.42f);V hc(hy*hy*.16f,0,.02f);F ht=(len(V(p.x-hc.x,0,p.z-hc.z))-mixf(.2f,.03f,hy))*.85f;U(h,max(ht,max(1.77f-p.y,p.y-2.19f)),RED);U(h,len(p-V(.20f,2.17f,.02f))-.075f+.015f*noise(p*40.f),WHITE);}
static void snowman(H&h,V p){F b=len(p-V(0,1,0))-1.5f;if(b>h.d)return;if(b>.5f){U(h,b+.2f,SNOW);return;}
 F d=len(p-V(0,.42f,0))-.52f;d=smin(d,len(p-V(0,1.12f,0))-.38f,.1f);d=smin(d,len(p-V(0,1.66f,0))-.27f,.07f);d+=.03f*(fbm(p*5.f,3)-.5f);U(h,d,SNOW);
 U(h,cap(p,V(0,1.66f,-.25f),V(.05f,1.62f,-.56f),.045f,.008f),CARROT);V q(fabsf(p.x),p.y,p.z);U(h,len(q-V(.10f,1.75f,-.235f))-.034f,BLACK);
 for(int i=0;i<3;i++)U(h,len(p-V(0,1.28f-.17f*i,-.375f+.02f*fabsf(i-1.f)))-.034f,BLACK);
 U(h,min(cyl(p-V(0,1.88f,0),.34f,.02f),cyl(p-V(0,2.06f,0),.22f,.18f)),BLACK);U(h,cyl(p-V(0,1.94f,0),.226f,.045f),RED);U(h,box(p-V(0,2.26f,0),V(.2f,.03f,.2f),.03f),SNOW);
 U(h,tor(p-V(0,1.42f,0),.27f,.075f),RED);U(h,box(p-V(.17f,1.18f,-.36f),V(.07f,.22f,.03f),.02f),RED);
 U(h,cap(q,V(.33f,1.2f,0),V(.85f,1.5f,-.05f),.025f,.012f),BARK);U(h,cap(q,V(.68f,1.41f,-.03f),V(.74f,1.6f,-.05f),.014f,.007f),BARK);}
static void sleigh(H&h,V p){ // faces +x
 F x=p.x,az=fabsf(p.z);F back=ss(-.6f,-1.1f,x)*.55f+ss(.55f,1.15f,x)*.35f;F top=.95f+back,bot=.42f+ss(.5f,1.2f,x)*.3f+ss(-.8f,-1.2f,x)*.12f;
 F d=max(max(fabsf(x)-1.12f,az-.42f),max(p.y-top,bot-p.y));F in=max(max(fabsf(x)-1.02f,az-.35f),max(p.y-top-1,bot+.1f-p.y));d=max(d,-in)*.6f;U(h,d-.02f,RED,2);
 F rim=max(max(fabsf(p.y-top)-.035f,az-.47f),fabsf(x)-1.15f);rim=max(rim,-max(max(fabsf(x)-1.02f,az-.36f),-9.f))*.6f;U(h,rim,GOLD);
 V q(x,p.y,az);F ru=cap(q,V(-1.25f,.1f,.33f),V(1.1f,.1f,.33f),.03f,.03f);ru=min(ru,cap(q,V(1.1f,.1f,.33f),V(1.5f,.32f,.33f),.03f,.03f));ru=min(ru,cap(q,V(1.5f,.32f,.33f),V(1.45f,.6f,.33f),.03f,.025f));for(int i=-1;i<=1;i++)ru=min(ru,cap(q,V(i*.7f,.1f,.33f),V(i*.7f,.5f,.33f),.024f,.024f));U(h,ru,GOLD);
 F sk=ell(p-V(-.62f,1.42f,0),V(.5f,.52f,.38f))+.05f*(fbm(p*4.f,3)-.5f);U(h,sk*.8f,SACK);
 H s={h.d,h.m,h.k};V sp=p-V(.25f,.18f,0);sp=V(-sp.z,sp.y,-sp.x);santa(s,sp,true);if(s.d<h.d)h=s;}
static H mp(V p){H h={1e9,SNOW,0};
 if(SC<=1||SC==3){
  U(h,(p.y-ground(p.x,p.z))*(p.z>45?.45f:.75f),SNOW); if(SC==3)U(h,p.y,ICE);
  for(size_t i=0;i<trees.size();i++){T&t=trees[i];F dx=p.x-t.x,dz=p.z-t.z;F b=sqrtf(dx*dx+dz*dz)-t.R*1.15f;if(b>h.d)continue;F gy=t.s*0+ground(t.x,t.z)-.1f;F by=max(b,p.y-gy-t.H);if(by>.8f){U(h,by,NEEDLE);continue;}int m;F d=spruce(V(dx,p.y-gy,dz),t.H,t.R,t.s,m);U(h,d,m,i);}
  for(size_t i=0;i<cabs.size();i++){Cab&c=cabs[i];V q=rotY(p-V(c.x,ground(c.x,c.z)-.12f,c.z),c.a)*(1/c.s);H k={h.d/c.s,h.m,h.k};cabin(k,q,i);if(k.d*c.s<h.d){h=k;h.d*=c.s;}}
 }
 if(SC==1||SC==2){V c(big.x,SC==1?ground(0,0)-.1f:0,big.z);V q=p-c;F b=max(sqrtf(q.x*q.x+q.z*q.z)-big.R*1.2f,q.y-big.H-.8f);if(b<h.d){if(b>.7f)U(h,b,NEEDLE);else{int m;F sd=spruce(q,big.H,big.R,big.s,m);U(h,sd,m,99);
   for(auto&o:orns){F dy=q.y-o.p.y;if(fabsf(dy)-o.r>h.d)continue;U(h,len(q-o.p)-o.r,ORN,o.k);}
   for(auto&o:bulbs){if(o.k>=100)continue;F dy=q.y-o.p.y;if(fabsf(dy)-o.r>h.d)continue;U(h,len(q-o.p)-o.r,BULB,o.k);}
   V s=q-V(0,big.H+.12f*big.H/7,0);F sc=big.H/7;s=s*(1/sc);F an=atan2f(s.x,s.y),rr=sqrtf(s.x*s.x+s.y*s.y);F w=fabsf(fr(an/1.25664f+.5f)-.5f)*2;F st=max(rr-mixf(.52f,.21f,powf(w,.75f)),fabsf(s.z)-.09f*cl(1.2f-rr*1.8f))*.6f;U(h,st*sc,STAR);}}}
 if(SC==1){
  F X[7]={-1.9f,-.95f,.15f,1.15f,2.05f,-1.4f,.7f},Z[7]={-1.5f,-2.2f,-2.35f,-2.0f,-1.35f,-3.0f,-3.0f},S[7]={.42f,.36f,.45f,.34f,.42f,.24f,.22f},Y[7]={.42f,.5f,.34f,.42f,.3f,.2f,.24f};
  for(int i=0;i<7;i++){V q=rotY(p-V(X[i],ground(X[i],Z[i])+Y[i]-.04f,Z[i]),.5f*sinf(i*5.f));F b=len(q)-.9f;if(b>h.d)continue;U(h,box(q,V(S[i],Y[i],S[i]),.03f),GIFT,i);U(h,min(box(q,V(.07f,Y[i]+.012f,S[i]+.012f),.02f),box(q,V(S[i]+.012f,Y[i]+.012f,.07f),.02f)),RIB,i);
   V a=q-V(0,Y[i]+.08f,0);a.x=fabsf(a.x)-.11f;U(h,ell(a,V(.12f,.08f,.06f)),RIB,i);}
  V s=p-V(-3.7f,ground(-3.7f,-2.6f)-.02f,-2.6f);santa(h,rotY(s*(1/1.12f),-.25f),false);
  V m=p-V(3.75f,ground(3.75f,-2.4f)-.05f,-2.4f);snowman(h,rotY(m,.3f));
 }
 if(SC==3){V q=p-V(-3.4f,ground(-3.4f,3.4f)-.03f,3.4f);deer(h,rotY(q,.35f),-1,false);V r=p-V(3.9f,ground(3.9f,4.1f)-.03f,4.1f);r=rotY(r,3.6f);deer(h,r,-1,false);}
 if(SC==4){sleigh(h,p-V(-5.2f,0,0));
  for(int i=0;i<3;i++){deer(h,p-V(-2.3f+i*2.35f,.12f*sinf(i*2.f+phase*2)+.15f,0),(phase+i)%2,i==2);}
  V q(p.x,p.y,fabsf(p.z));U(h,cap(q,V(-3.8f,.85f,.12f),V(3,1.25f,.2f),.018f,.018f),LEATHER);}
 if(SC==2){
  F W=box(p-V(0,1.7f,.55f),V(9,2.2f,.5f));V op(p.x,p.y-.62f,p.z);F ho=box(op,V(.88f,.62f,.62f));F arch=ho;
  U(h,max(W,-arch),WALL);
  F bx=box(p-V(0,1.75f,-.14f),V(1.75f,1.85f,.26f));if(bx<h.d+.1f){F ry=floorf(p.y/.105f);F u=fr((p.x+(fmodf(fabsf(ry),2)?.13f:0))/.26f)*.26f,v=fr(p.y/.105f)*.105f;F mo=min(min(u,.26f-u),min(v,.105f-v));F rel=.018f*ss(.004f,.014f,mo)+.008f*noise(p*25.f);U(h,max(bx-rel+.01f,-arch)*.75f,BRICK,(int)(floorf((p.x+(fmodf(fabsf(ry),2)?.13f:0))/.26f)*7+ry*13));}
  U(h,-box(p-V(0,.62f,.1f),V(.88f,.64f,.62f))<0?1e3f:max(box(p-V(0,.62f,.35f),V(1.0f,.75f,.5f)),-ho),STONE,1);
  U(h,box(p-V(0,1.66f,-.36f),V(1.98f,.075f,.36f),.02f)+.004f*noise(V(p.x*3,p.y*30,p.z*30)),WOOD);U(h,box(p-V(0,1.55f,-.32f),V(1.86f,.05f,.28f),.02f),WOOD);
  U(h,box(p-V(0,.04f,-.8f),V(1.5f,.05f,.5f),.02f),STONE);
  U(h,p.y-0.f,FLOOR);U(h,3.35f-p.y,WALL,1);U(h,p.x+4.3f,WALL,2);U(h,4.6f-p.x,WALL,2);
  U(h,box(p-V(.1f,.012f,-2.5f),V(1.7f,.02f,.95f),.01f)+.006f*noise(p*60.f),RUG);
  V lg=p-V(0,.17f,-.05f);U(h,cap(lg,V(-.55f,0,.12f),V(.55f,.02f,.1f),.085f,.08f)+.015f*noise(p*20.f),BARK,1);U(h,cap(lg,V(-.5f,.02f,-.14f),V(.52f,0,-.12f),.08f,.085f)+.015f*noise(p*20.f),BARK,1);U(h,cap(lg,V(-.45f,.15f,-.08f),V(.42f,.17f,.1f),.075f,.07f)+.015f*noise(p*20.f),BARK,1);
  for(int s=0;s<4;s++){F x0=s<2?-1.38f+s*.32f+.0f:1.06f+(s-2)*.32f;V q=p-V(x0,1.08f,-.50f);F b=len(q)-.5f;if(b>h.d)continue;F c=smin(cap(q,V(0,.38f,0),V(0,.0f,0),.085f,.09f),cap(q,V(0,-.03f,0),V(.13f,-.09f,0),.09f,.075f),.05f);c=max(c,-(c+.0f)-9);U(h,ell(V(0,0,0),V(1,1,1))*0+c,s%2?GARL:RED,3);U(h,cyl(q-V(0,.40f,0),.112f,.065f)+.01f*noise(p*40.f),WHITE);}
  if(fabsf(p.x)<2.2f){F sg=.10f*fabsf(sinf((p.x)*3.14159f/.98f));F g=len(V(0,p.y-1.66f+sg,p.z+.74f))-.075f-.055f*noise(p*22.f)-.02f*noise(p*60.f);g=max(g,fabsf(p.x)-1.98f);U(h,g*.6f,GARL);}
  F wr=tor(V(p.x,p.z+.45f,p.y-2.45f),.34f,.085f)-.05f*noise(p*20.f)-.02f*noise(p*55.f);U(h,wr*.6f,GARL);V bw(fabsf(p.x)-.1f,p.y-2.12f,p.z+.58f);U(h,ell(bw,V(.12f,.07f,.04f)),RED);U(h,cap(V(fabsf(p.x),p.y,p.z),V(.02f,2.1f,-.57f),V(.1f,1.88f,-.56f),.03f,.04f),RED);
  for(auto&o:bulbs){if(o.k<100)continue;U(h,len(p-o.p)-o.r,BULB,o.k-100);}
  for(int s=-1;s<=1;s+=2)for(int j=0;j<2;j++){V q=p-V(s*(1.55f-j*.27f),1.74f,-.36f);F ht=j?.17f:.27f;U(h,cyl(q-V(0,ht*.5f,0),.045f,ht*.5f),WAX);U(h,cyl(q,.085f,.018f),GOLD);U(h,ell(q-V(0,ht+.055f,0),V(.016f,.045f,.016f)),FLAME);}
  V w=p-V(-3.05f,1.9f,.02f);F fr2=max(box(w,V(.72f,.95f,.09f)),-box(w,V(.60f,.83f,1)));U(h,fr2,WAX,1);U(h,box(w-V(0,0,.02f),V(.62f,.85f,.02f)),NIGHT);U(h,min(box(w,V(.025f,.85f,.05f)),box(w,V(.62f,.025f,.05f))),WAX,1);U(h,box(w-V(0,-.98f,-.08f),V(.82f,.04f,.14f),.01f),WAX,1);
  for(int s=-1;s<=1;s+=2){F fold=.035f*sinf((p.x)*28);U(h,box(w-V(s*.86f,-.05f,-.12f),V(.2f,1.15f,.05f),.03f)*.7f+fold*.5f,RED,4);}
  V a=rotY(p-V(-2.55f,0,-1.75f),-.75f);F ab=len(a-V(0,.6f,0))-1.2f;if(ab<h.d){if(ab>.4f)U(h,ab+.1f,LEATHER);else{F c=box(a-V(0,.36f,0),V(.5f,.2f,.48f),.09f);c=smin(c,box(a-V(0,.82f,.42f),V(.5f,.52f,.13f),.12f),.05f);V q(fabsf(a.x),a.y,a.z);c=smin(c,box(q-V(.53f,.5f,0),V(.12f,.26f,.5f),.11f),.04f);c=min(c,box(a-V(0,.55f,-.06f),V(.39f,.09f,.42f),.07f));U(h,c,LEATHER,1);U(h,cyl(V(fmodf(q.x,1)-.42f,q.y-.08f,fabsf(q.z)-.38f),.035f,.09f),WOOD);}}
  F X[4]={2.35f,2.95f,3.5f,2.6f},Z[4]={-1.75f,-2.0f,-1.7f,-2.25f},S[4]={.24f,.27f,.2f,.15f},Y[4]={.2f,.15f,.26f,.1f};
  for(int i=0;i<4;i++){V q=rotY(p-V(X[i],Y[i],Z[i]),.5f*sinf(i*5.f));U(h,box(q,V(S[i],Y[i],S[i]),.015f),GIFT,i);U(h,min(box(q,V(.04f,Y[i]+.008f,S[i]+.008f)),box(q,V(S[i]+.008f,Y[i]+.008f,.04f))),RIB,i);}
 }
 return h;}
static V bulbc(int k){static int c[]={0xff3b2a,0xffb52e,0x36e060,0x3a90ff,0xff9a3c};return rgb(c[k%5]);}
static V moon;static V sky(V d,bool prim){F y=cl(d.y);
 if(SC==2||SC==4)return V();
 V c;if(SC==0)c=mix(rgb(0x4a5a8c),rgb(0x0b1433),powf(y,.42f))*.75f;else if(SC==1)c=mix(rgb(0x3d5878),rgb(0x081224),powf(y,.45f))*.8f;else c=mix(rgb(0x27466a),rgb(0x050a1a),powf(y,.4f))*.7f;
 F m=dot(d,moon);if(SC==0){c=c+rgb(0xa8bce8)*(.40f*powf(cl(m),260)+.13f*powf(cl(m),16));if(prim){F r=acosf(min(m,1.f))/.042f;if(r<1.1f){V u=nrm(cross(moon,V(0,1,0))),v=cross(u,moon);F a=dot(d,u)/.042f,b=dot(d,v)/.042f;F t=.62f+.7f*(fbm(V(a*1.6f+4,b*1.6f,2),4)-.28f);c=mix(c,V(1.0f,.95f,.84f)*1.15f*cl(t,.35f,1.1f),ss(1.03f,.95f,r));}}}
 if(!prim)c=c*(SC==0?2.3f:SC==3?3.2f:1.6f);return c;}
static V alb(H&h,V p,V n,F&gl,F&rough){gl=0;rough=.5f;V c;
 switch(h.m){case SNOW:c=V(.88f,.91f,.96f);gl=.03f;rough=.4f;break;case NEEDLE:c=mix(V(.018f,.055f,.028f),V(.05f,.12f,.045f),noise(p*9.f));if(SC>0&&h.k==99)c=c*1.5f;break;
 case BARK:c=h.k==1?V(.05f,.03f,.02f):V(.12f,.075f,.045f);break;case LOG:c=mix(V(.20f,.10f,.05f),V(.32f,.18f,.09f),noise(V(p.x*2,p.y*9,p.z*2)));break;case WOOD:c=mix(V(.17f,.085f,.04f),V(.30f,.16f,.07f),noise(V(p.x*2.5f,p.y*40,p.z*30)));gl=SC==2?.06f:.02f;rough=.3f;break;
 case BRICK:{F t=h3(h.k,3,7);c=mix(V(.30f,.085f,.05f),V(.46f,.17f,.10f),t);c=c*(.75f+.5f*noise(p*18.f));F ry=floorf(p.y/.105f);F u=fr((p.x+(fmodf(fabsf(ry),2)?.13f:0))/.26f)*.26f,v=fr(p.y/.105f)*.105f;F mo=min(min(u,.26f-u),min(v,.105f-v));if(mo<.009f)c=V(.36f,.31f,.27f);F so=ss(1.1f,.1f,len(V(p.x*.9f,p.y-1.15f,0)));c=c*(1-.55f*so);break;}
 case STONE:c=h.k==1?V(.03f,.022f,.018f):V(.26f,.24f,.23f)*(.7f+.6f*noise(p*7.f));break;case ORN:{int k[]={0xc01020,0xe0a020,0x1f58c0,0xd8d8e4,0xb01030};c=rgb(k[h.k%5]);gl=.35f;rough=.08f;break;}
 case GIFT:{int k[]={0xb81722,0x1b7a3a,0x1f4fa8,0xe8dcc4,0xa01830,0x17683a,0xd0a040};c=rgb(k[h.k%7]);gl=.06f;rough=.25f;break;}case RIB:{int k[]={0xf0c050,0xd42030,0xe8ecf4,0xb81722,0xf0c050,0xf0e8d8,0xb01828};c=rgb(k[h.k%7]);gl=.15f;rough=.2f;break;}
 case CARROT:c=V(.85f,.28f,.04f);break;case BLACK:c=V(.015f,.015f,.018f);gl=.05f;rough=.2f;break;case ICE:c=V(.02f,.05f,.075f);break;
 case WALL:{if(h.k==1){c=V(.45f,.38f,.30f);break;}F s=ss(.42f,.5f,fabsf(fr(p.x/.36f)-.5f));c=mix(V(.16f,.055f,.05f),V(.22f,.085f,.07f),s);if(p.y<.95f){c=V(.34f,.25f,.17f);F g=fr(p.x/.5f);if(g<.04f||p.y>.9f&&p.y<.92f)c=c*.45f;}break;}
 case FLOOR:{F z=p.z/.16f,i=floorf(z);F u=(p.x+h3(i,1,1)*2)/1.6f;c=mix(V(.17f,.08f,.035f),V(.30f,.155f,.07f),.5f*h3(i,floorf(u),2)+.5f*noise(V(p.x*3,0,p.z*40)));if(fr(z)<.05f)c=c*.4f;gl=.07f;rough=.22f;break;}
 case RED:c=SC==2&&h.k==4?V(.30f,.02f,.025f):V(.55f,.018f,.022f);if(h.k==2){gl=.12f;rough=.15f;}break;case WHITE:c=V(.88f,.86f,.82f);break;case DEER:c=mix(V(.24f,.13f,.065f),V(.36f,.22f,.12f),noise(p*6.f));if(n.y<-.5f)c=V(.5f,.42f,.34f);break;
 case WAX:c=V(.82f,.78f,.68f);break;case GARL:c=mix(V(.015f,.06f,.02f),V(.05f,.16f,.05f),noise(p*30.f));break;case SKIN:c=h.k?V(.75f,.30f,.24f):V(.78f,.48f,.35f);break;case GOLD:c=V(.85f,.55f,.18f);gl=.5f;rough=.2f;break;
 case LEATHER:c=h.k?V(.20f,.07f,.035f):V(.14f,.06f,.03f);gl=.06f;rough=.35f;break;case RUG:{F a=fabsf(p.x-.1f)/1.7f,b=fabsf(p.z+2.5f)/.95f,e=max(a,b);c=e>.93f?V(.6f,.5f,.35f):e>.8f?V(.10f,.12f,.2f):V(.32f,.035f,.04f);if(e<.8f&&fmodf(floorf(fabsf(p.x+p.z)*5)+floorf(fabsf(p.x-p.z)*5),2)==0)c=c*.7f+V(.05f,.035f,.02f);break;}
 case SACK:c=V(.30f,.18f,.09f)*(.8f+.4f*noise(p*8.f));break;default:c=V(.5f,.5f,.5f);}
 bool out=SC!=2&&SC!=4; if(out&&(h.m==NEEDLE||h.m==WOOD||h.m==BARK||h.m==DEER||h.m==GIFT||h.m==RIB||h.m==STONE)){F k=n.y+.45f*(noise(p*(h.m==NEEDLE?5.f:3.f))-.5f);F th=h.m==DEER?1.02f:h.m==NEEDLE?(h.k==99?.50f:.30f):h.m==GIFT||h.m==RIB?1.05f:.75f;F s=ss(th,th+.15f,k);c=mix(c,V(.86f,.89f,.95f),s);}
 if(SC==0||SC==3)if(h.m==SNOW&&p.z>50){F s=ss(.80f,.62f,n.y);c=mix(c,V(.09f,.10f,.13f),s);}
 return c;}
static V emit(H&h,V p){if(h.m==WIN){F f=.75f+.5f*noise(p*2.6f);return V(1.0f,.50f,.15f)*4.2f*f;}if(h.m==BULB)return bulbc(h.k)*(SC==4?4.f:3.5f)+V(.25f,.2f,.15f);if(h.m==STAR)return V(1.0f,.62f,.16f)*1.5f;if(h.m==FLAME)return V(1,.6f,.2f)*9;return V();}
static F Tmax=260;
static bool march(V o,V d,F tm,H&h,F&t,F t0=0.f){t=t0;for(int i=0;i<230;i++){h=mp(o+d*t);if(h.d<.0006f+t*.0009f)return true;t+=h.d;if(t>tm)return false;if(o.y+d.y*t>75&&d.y>0)return false;}return h.d<.02f+t*.004f;}
static bool vis(V o,V d,F tm){F t=.02f;for(int i=0;i<90;i++){F q=mp(o+d*t).d;if(q<.0015f)return false;t+=max(q,.004f);if(t>tm||(d.y>0&&o.y+d.y*t>60))return true;}return true;}
static V normal(V p,F e){V k1(1,-1,-1),k2(-1,-1,1),k3(-1,1,-1),k4(1,1,1);return nrm(k1*mp(p+k1*e).d+k2*mp(p+k2*e).d+k3*mp(p+k3*e).d+k4*mp(p+k4*e).d);}
static V hemi(V n,Rng&r){F a=6.28318f*r(),z=2*r()-1,s=sqrtf(1-z*z);return nrm(n*1.001f+V(s*cosf(a),s*sinf(a),z));}
static V AUR(.07f,.30f,.21f);
static void trace(V o,V d,Rng&rn,V&A,V&B,F&dep,int&kind,V&N0){V th(1,1,1);kind=255;dep=1e3;N0=V();bool spec=true;V mooncol=SC==0?V(.62f,.72f,1.0f)*1.15f:SC==1?V(.45f,.58f,.9f)*.5f:SC==3?V(.4f,.55f,.9f)*.22f:SC==4?V(.8f,.86f,1.0f)*1.4f:V();
 for(int b=0;b<(SC==2?4:3);b++){H h;F t;if(!march(o,d,Tmax,h,t)){A=A+th*sky(d,b==0);if(SC==3&&b)B=B+th*AUR*(.25f+.75f*cl(d.y))*.9f;if(SC==4&&b)A=A+th*V(.16f,.2f,.34f);if(b==1&&kind==ICE)kind=254;return;}
  V p=o+d*t;V n=normal(p,.002f+t*.0009f);if(b==0){dep=t;kind=h.m;N0=n;}
  F fog=SC==2||SC==4||b?0:1-expf(-max(t-6,0.f)*(SC==0?.0062f:.0055f));if(fog>0){V fc=SC==0?rgb(0x5a6ba0)*.62f:SC==1?rgb(0x35506f)*.6f:rgb(0x1f3d5c)*.55f;A=A+th*fc*fog;if(SC==3)B=B+th*AUR*.07f*fog;th=th*(1-fog);}
  V e=emit(h,p);if(e.x+e.y>0){if(spec)B=B+th*e;return;}
  if(h.m==NIGHT){if(spec){F y=(p.y-1.05f)/1.7f;V c=mix(rgb(0x6f86b8),rgb(0x0e1a3c),cl(y*1.2f));if(p.y<1.35f+.08f*sinf(p.x*4))c=rgb(0xa9bce4)*.7f;F tx=fabsf(fr(p.x*2.2f)-.5f);if(p.y<1.75f-tx*1.1f&&p.y>1.33f)c=rgb(0x101d30);A=A+th*c*.55f;}return;}
  F gl,ro;V c=alb(h,p,n,gl,ro);
  if(h.m==ICE){F fz=.04f+.96f*powf(1-cl(-dot(d,n)),5);F sc=noise(V(p.x*.6f,1,p.z*.25f));F sn=ss(.52f,.75f,fbm(V(p.x*.35f,3,p.z*.16f),4));if(rn()<sn*.75f)c=V(.6f,.68f,.76f);else{F w=.004f+.012f*sc;n=nrm(V((noise(V(p.x*2,0,p.z*.7f))-.5f)*w*2,1,(noise(V(p.x*2,9,p.z*.7f))-.5f)*w*2)+V((rn()-.5f)*w,0,(rn()-.5f)*w));F pr=.35f+.65f*fz;if(rn()<pr){d=d-n*(2*dot(d,n));o=p+n*.01f;th=th*(fz*.75f+.25f)*(1/pr)*.9f;spec=true;continue;}c=V(.03f,.07f,.10f);}}
  if(gl>0){F f=gl+(1-gl)*powf(1-cl(-dot(d,n)),5)*(1-ro);if(rn()<f){V r=d-n*(2*dot(d,n));V j=hemi(n,rn);d=nrm(r+(j-n)*ro);if(dot(d,n)<=0)d=j;o=p+n*.004f;if(h.m==GOLD||h.m==ORN)th=th*mix(c,V(1,1,1),h.m==ORN?.35f:.1f);spec=true;continue;}}
  th=th*c;V q=p+n*(.004f+t*.0006f);
  if(mooncol.z>0){V md=nrm(moon+V(rn()-.5f,rn()-.5f,rn()-.5f)*.035f);F nd=dot(n,md);if(h.m==SNOW)nd=max(nd*.85f+.12f,0.f)*(nd>-.14f);if(nd>0&&vis(q,md,120))A=A+th*mooncol*nd;}
  if(SC==0){V fd=nrm(V(-.4f,.55f,-.73f));A=A+th*V(.72f,.82f,1.0f)*(.17f*max(dot(n,fd),0.f));}
  if(!lights.empty()){int ns=b==0?3:1;for(int k=0;k<ns;k++){L&l=lights[min((int)(rn()*lights.size()),(int)lights.size()-1)];V lp=l.p+V(rn()-.5f,rn()-.5f,rn()-.5f)*(2*l.r);V w=lp-q;F r=len(w);w=w*(1/r);F nd=dot(n,w);if(nd<=0)continue;F f=nd/(r*r+.02f)*lights.size()/ns;if(len(l.n)>0){F co=-dot(w,l.n);if(co<=0)continue;f*=co;}f=min(f,(SC==2?3.2f:60.f)*lights.size()/ns);if(vis(q,w,r-.06f))(l.r<0?A:B)=(l.r<0?A:B)+th*l.c*f;}}
  if(SC==2){A=A+th*V(.020f,.019f,.024f);}
  d=hemi(n,rn);o=q;spec=false;}
}
static void lightCab(Cab&c){F gy=ground(c.x,c.z)-.12f;auto w=[&](V l,V n,F k){V p=rotY(l*c.s,-c.a)+V(c.x,gy,c.z);lights.push_back({p,V(1.0f,.47f,.13f)*k*c.s*c.s,rotY(n,-c.a),.12f});};w(V(-1.35f,1.15f,-1.9f),V(0,0,-1),1.5f);w(V(1.35f,1.15f,-1.9f),V(0,0,-1),1.5f);w(V(2.45f,1.15f,0),V(1,0,0),1.7f);}
static void deco(int no,int nb,F sz,F lum){V c(big.x,SC==1?ground(0,0)-.1f:0,big.z);
 for(int i=0;i<no;i++){F u=(i+.5f)/no,y=.10f+.82f*(1-sqrtf(1-u*.97f));F a=i*2.39996f;F r=big.R*powf(1-y,.92f)*.80f;orns.push_back({V(cosf(a)*r,y*big.H,sinf(a)*r),sz*(.8f+.5f*h3(i,1,1)),i*7%5});}
 for(int i=0;i<nb;i++){F u=(i+.5f)/nb,y=.10f+.86f*(1-sqrtf(1-u*.98f));F a=i*2.39996f*1.37f+1;F r=big.R*powf(1-y,.92f)*.88f+.03f;V p(cosf(a)*r,y*big.H,sinf(a)*r);bulbs.push_back({p,sz*.42f,i%5});lights.push_back({c+p*1.0f+V(cosf(a),.2f,sinf(a))*(sz*.9f),(bulbc(i)+V(.25f,.13f,.05f))*lum,V(),.01f});}
 for(int i=0;i<nb/8+1;i++)lights.push_back({c+V(0,big.H*1.02f,-.4f*big.H/7),V(1,.62f,.2f)*lum*3.2f,V(),.05f});}
int main(int c,char**v){SC=atoi(v[1]);int W=atoi(v[2]),Hh=atoi(v[3]),S=atoi(v[4]);if(SC==5){SC=4;phase=1;}
 V eye,at;F fov=.8f;Rng g{12345};
 if(SC==0){eye=V(0,3.0f,-17.5f);at=V(0,4.3f,0);fov=1.08f;moon=nrm(V(.33f,.325f,1.0f));cabs={{-6.6f,-1.0f,-.45f,1.05f},{6.4f,1.5f,.42f,1.05f},{-.6f,11,-.12f,1.0f},{13,12,-.5f,1},{-13.5f,12,.5f,1}};for(auto&q:cabs)lightCab(q);
  for(int i=0;i<110;i++){F x=(g()-.5f)*74,z=2+g()*44;F Ht=4+g()*4.5f;bool ok=true;for(auto&q:cabs)if(hypotf(x-q.x,z-q.z)<4.6f||(z<q.z&&z>q.z-9&&fabsf(x-q.x)<3))ok=false;if(z<14&&fabsf(x)<3)ok=false;for(auto&t:trees)if(hypotf(x-t.x,z-t.z)<2)ok=false;if(ok)trees.push_back({x,z,Ht,Ht*.27f,i});}
  trees.push_back({-11.2f,-5,6.6f,1.75f,3});trees.push_back({10.6f,-4.5f,7.2f,1.9f,8});trees.push_back({.9f,-3.2f,2.2f,.7f,5});}
 if(SC==1){eye=V(0,2.1f,-14);at=V(0,3.45f,0);fov=1.02f;moon=nrm(V(-.7f,.75f,-.35f));big={0,0,7,2.5f,4};deco(70,150,.105f,.085f);
  for(int i=0;i<90;i++){F x=(g()-.5f)*60,z=6+g()*34;F Ht=4+g()*4.5f;bool ok=hypotf(x+8.5f,z-9)>4.5f&&!(x<-4&&x>-12&&z<9);for(auto&t:trees)if(hypotf(x-t.x,z-t.z)<1.8f)ok=false;if(ok)trees.push_back({x,z,Ht,Ht*.27f,i});}cabs={{-8.5f,9,-.35f,1}};lightCab(cabs[0]);}
 if(SC==2){eye=V(0,1.5f,-5.9f);at=V(0,1.5f,0);fov=1.24f;moon=V(0,1,0);big={3.0f,-.95f,2.65f,.92f,2};deco(46,70,.05f,.012f);lights.clear();
  for(int i=0;i<26;i++){F x=-1.9f+i*3.8f/25;bulbs.push_back({V(x,1.63f-.10f*fabsf(sinf(x*3.14159f/.98f)),-.85f),.016f,100+i%5});}
  for(int i=0;i<14;i++){F a=i*.4488f;bulbs.push_back({V(cosf(a)*.34f,2.45f+sinf(a)*.34f,-.60f),.014f,100+i%5});}
  F fx[6]={-.42f,-.2f,0,.2f,.42f,0};for(int i=0;i<6;i++)lights.push_back({V(fx[i],.42f+(i==5?.25f:0)+.05f*(i%2),-.42f),V(1.0f,.40f,.10f)*1.5f,V(),.12f});
  for(int s=-1;s<=1;s+=2)for(int j=0;j<2;j++)lights.push_back({V(s*(1.55f-j*.27f),1.74f+(j?.25f:.36f),-.36f),V(1,.52f,.18f)*.13f,V(),-.012f});
  lights.push_back({V(-3.05f,2.0f,-.3f),V(.3f,.45f,.95f)*.35f,V(0,0,-1),-.4f});for(int i=0;i<3;i++)lights.push_back({V(2.4f+i*.5f,.8f+i*.5f,-2.0f),V(1,.6f,.3f)*.10f,V(),-.3f});lights.push_back({V(0,3.0f,-4.2f),V(1,.72f,.5f)*1.5f,V(),-.6f});}
 if(SC==3){eye=V(0,1.75f,-3.2f);at=V(0,3.75f,10);fov=1.25f;moon=nrm(V(-.6f,.6f,-.5f));
  for(int i=0;i<150;i++){F x=(g()-.5f)*110,z=34+g()*18;F Ht=4+g()*6;bool ok=hypotf(x-9,z-34)>5;for(auto&t:trees)if(hypotf(x-t.x,z-t.z)<2)ok=false;if(ok)trees.push_back({x,z,Ht,Ht*.26f,i});}
  trees.push_back({-9.2f,5.5f,6.2f,1.6f,3});trees.push_back({-11.5f,9,7.5f,1.9f,6});trees.push_back({9.6f,5.8f,5.4f,1.45f,9});trees.push_back({12.6f,9.5f,8,2.1f,1});cabs={{9,35.5f,-.1f,1.35f}};lightCab(cabs[0]);}
 if(SC==4){eye=V(-1,1.6f,-30);at=V(-1,1.35f,0);fov=.0f;moon=nrm(V(.35f,.8f,-.5f));}
 V f=nrm(at-eye),r=nrm(cross(V(0,1,0),f)),u=cross(f,r);F tf=tanf(fov*.5f);
 vector<F> out((size_t)W*Hh*11);
 #pragma omp parallel for schedule(dynamic,2)
 for(int y=0;y<Hh;y++)for(int x=0;x<W;x++){Rng rn{(uint32_t)(y*W+x)*2654435761u+77u};for(int i=0;i<4;i++)rn();V A,B,N;F D=0;int cnt[256]={0};
  for(int s=0;s<S;s++){F px=(x+rn()-W*.5f)/(W*.5f),py=(Hh*.5f-y-rn())/(W*.5f);V o=eye,d;if(SC==4){o=eye+r*(px*6.0f)+u*(py*6.0f);d=f;}else d=nrm(f+r*(px*tf)+u*(py*tf));
   V a,b,n;F dp;int k;trace(o,d,rn,a,b,dp,k,n);auto cp=[](V q){F m=max(q.x,max(q.y,q.z));return m>6?q*(6/m):q;};A=A+cp(a);B=B+cp(b);N=N+n;D+=min(dp,300.f);cnt[k]++;}
  F*q=&out[((size_t)y*W+x)*11];F k=1.f/S;q[0]=A.x*k;q[1]=A.y*k;q[2]=A.z*k;q[3]=B.x*k;q[4]=B.y*k;q[5]=B.z*k;q[6]=cnt[255]*k;q[7]=cnt[254]*k;q[8]=D*k;q[9]=N.x*k;q[10]=N.y*k;}
 FILE*fp=fopen(v[5],"wb");fwrite(out.data(),4,out.size(),fp);fclose(fp);
 if(SC==1||SC==2){fp=fopen((string(v[5])+".bulbs").c_str(),"w");V c0(big.x,SC==1?ground(0,0)-.1f:0,big.z);for(auto&o:bulbs){V p=o.k>=100?o.p:c0+o.p;V w=p-eye;F z=dot(w,f);H h;F t;V d=nrm(w);if(march(eye,d,99,h,t)&&t>len(w)-.12f)fprintf(fp,"%f %f %d\n",dot(w,r)/z/tf*.5f+.5f,.5f-dot(w,u)/z/tf*.5f*W/Hh,o.k%5);}fclose(fp);}
}
