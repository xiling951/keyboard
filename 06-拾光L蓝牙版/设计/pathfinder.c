/* SG12L raster + multilayer path search. All lengths are mm except integer cells.
   Linking as a local DLL avoids serializing one bitmap per branch. The masks are
   geometric, independent of the final vector and fabrication checks. */
#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif
typedef struct { double face,rect,x,y,u,v,r,line,via; } item;
API void paint(uint8_t *mask,int nx,int ny,int sc,const item *a,int num){
  const int size=nx*ny;
  const double inv=1.0/sc;
  for(int k=0;k<num;++k){
    item m=a[k];
    int z=(int)m.face;
    double r1=m.line<0?-1:m.r+m.line,r2=m.via<0?-1:m.r+m.via;
    double rm=fmax(r1,r2);
    if(rm<0)continue;
    double px=m.x,py=m.y,dx=m.u-px,dy=m.v-py, den=dx*dx+dy*dy;
    double x1=fmin(px,m.u),x2=fmax(px,m.u),y1=fmin(py,m.v),y2=fmax(py,m.v);
    int i0=(int)((x1-rm)*sc), i1=(int)((x2+rm)*sc+1);
    int j0=(int)((y1-rm)*sc), j1=(int)((y2+rm)*sc+1);
    if(i0<0)i0=0;if(j0<0)j0=0;if(i1>=nx)i1=nx-1;if(j1>=ny)j1=ny-1;
    double a1=r1<0?-1:r1*r1,a2=r2<0?-1:r2*r2;
    if(den>0)den=1.0/den;
    for(int j=j0;j<=j1;++j){
      double y=j*inv;
      for(int i=i0;i<=i1;++i){
        int b=j*nx+i;
        double x=i*inv,ex=x-px,ey=y-py;
        if(m.rect>0.1){ex=fmax(0,fmax(x1-x,x-x2));ey=fmax(0,fmax(y1-y,y-y2));}
        else if(den>0){double t=fmin(1,fmax(0,(ex*dx+ey*dy)*den));ex-=t*dx;ey-=t*dy;}
        double ds=ex*ex+ey*ey;
        if(ds<=a1){
          if(z==0||z==2)mask[b]=1;
          if(z==1||z==2)mask[b+size]=1;
        }
        if(ds<=a2)mask[b+2*size]=1;
      }
    }
  }
}
typedef struct {int cost,prev;uint32_t gen;} node;
typedef struct {int key,f,cost;} elem;
static node* states; static int total;
static uint32_t gen=0;
static elem *heap;static int used,cap;
static inline int before(elem a,elem b){return a.f<b.f||(a.f==b.f&&a.cost>b.cost);}
static inline void offer(elem a){
  if(used+2>=cap){cap=cap*2+2048;heap=realloc(heap,sizeof(elem)*cap);}
  int i=++used;
  while(i>1&&before(a,heap[i/2])){heap[i]=heap[i/2];i/=2;}
  heap[i]=a;
}
static inline elem take(void){
  elem old=heap[1],t=heap[used--];int p=1;
  while(p*2<=used){
    int i=p*2;
    if(i+1<=used&&before(heap[i+1],heap[i]))++i;
    if(!before(heap[i],t))break;
    heap[p]=heap[i];p=i;
  }
  if(used)heap[p]=t;
  return old;
}
static inline int heuristic(int dx,int dy,int z,int tz,int cv,int priority){
  int x=abs(dx),y=abs(dy);
  int h=x>y?10*x+4*y:10*y+4*x;
  return h*priority/100+((tz!=2 && tz!=z)?cv:0);
}
/* trace endpoints: flat layer * nx*ny + y*nx + x. Goal may be plated (tz=2).
   Only immutable raster obstacles count here. The Python layer implements
   rip-up, reorder, obstacle restamping and verification between passes. */
API int walk_pen(const uint8_t *mask,int nx,int ny,const int *starts,int n,int tx,int ty,int tz,
             int cv,int bend,int priority,int *result,int nmax,int *visits,const uint8_t *soft,const uint16_t *history,int penalty){
  int size=nx*ny;
  if(total!=2*size){free(states);total=2*size;states=calloc((size_t)total,sizeof(node));}
  ++gen;if(!gen){memset(states,0,(size_t)total*sizeof(node));++gen;}
  int dy[8]={0,1,1,1,0,-1,-1,-1},dx[8]={1,1,0,-1,-1,-1,0,1},dk[8];
  for(int k=0;k<8;++k)dk[k]=dx[k]+dy[k]*nx;
  used=0;*visits=0;
  if((tz==2&&mask[ty*nx+tx]&&mask[ty*nx+tx+size])||(tz<2&&mask[ty*nx+tx+tz*size]))return -2;
  for(int i=0;i<n;++i){
    int key=starts[i]; if(key<0||key>=total||mask[key]||states[key].gen==gen)continue;
    int z=key/size,q=key-z*size,y=q/nx,x=q-y*nx;
    states[key]=(node){0,-1,gen};
    offer((elem){key,heuristic(x-tx,y-ty,z,tz,cv,priority),0});
  }
  if(!used)return -3;
  while(used){
    elem a=take();
    int key=a.key;
    if(states[key].cost!=a.cost)continue;
    ++*visits;
    int z=key>=size,q=key-z*size,y=q/nx,x=q-y*nx;
    if(x==tx&&y==ty&&(tz==2||tz==z)){
      int i=0;
      while(key>=0){if(i==nmax)return -4;result[i++]=key;key=states[key].prev;}
      return i;
    }
    int prev=states[key].prev,last=prev<0?0:key-prev;
    if(abs(last)==size)last=0;
    for(int dir=0;dir<8;++dir){
      int nk=key+dk[dir];if(mask[nk])continue;
      int cost=a.cost+((dir&1)?14:10);
      if(soft) cost += soft[nk]*penalty + history[nk];
      if(last&&dk[dir]!=last){
        if(last==-dk[dir])continue;
        cost+=bend;
        int ldy=last>1?1:last<-1?-1:0,ldx=last-ldy*nx;
        int dot=ldx*dx[dir]+ldy*dy[dir];
        if(dot<=0)cost+=dot==0?bend:6*bend;
      }
      if(states[nk].gen==gen&&states[nk].cost<=cost)continue;
      states[nk]=(node){cost,key,gen};
      int h=heuristic(x+dx[dir]-tx,y+dy[dir]-ty,z,tz,cv,priority);
      offer((elem){nk,cost+h,cost});
    }
    if(!mask[q+size*2]){
      int nk=q+(1-z)*size,cost=a.cost+cv;
      if(soft) cost += (soft[q+2*size]*6+soft[nk])*penalty + 3*history[q+2*size] + history[nk];
      if(!mask[nk]&&(states[nk].gen!=gen||states[nk].cost>cost)){
        states[nk]=(node){cost,key,gen};
        offer((elem){nk,cost+heuristic(x-tx,y-ty,1-z,tz,cv,priority),cost});
      }
    }
  }
  return -1;
}
API int walk(const uint8_t *mask,int nx,int ny,const int *starts,int n,int tx,int ty,int tz,
             int cv,int bend,int priority,int *result,int nmax,int *visits){
 return walk_pen(mask,nx,ny,starts,n,tx,ty,tz,cv,bend,priority,result,nmax,visits,NULL,NULL,0);
}

