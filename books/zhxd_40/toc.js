(function(){var D=[["g","上篇 第四种国家的出路"],["l","p01.html","自序"],["l","p02.html","第一章 导言"],["l","p03.html","第二章 经济建设"],["l","p04.html","第三章 人口政策"],["l","p05.html","第四章 分配问题"],["g","下篇 相关研究补编"],["l","p06.html","耕者何时有其田？"],["l","p07.html","中国农村的两种类型"],["l","p08.html","论耕者有其田及有田之后"],["l","p09.html","中国手工业的前途"],["l","p10.html","中国工业化问题的检讨"],["l","p11.html","中国工业化的途径"],["g","附录"],["l","p12.html","吴景超先生学术年表"],["l","p13.html","应是鸿蒙借君手——吴景超和他的《第四种国家的出路》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
