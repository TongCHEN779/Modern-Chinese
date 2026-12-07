(function(){var D=[["l","p01.html","第一章 幼童登帝位 少年显英才"],["l","p02.html","第二章 运筹帷幄灭三藩"],["l","p03.html","第三章 清郑之间时战时和 剿抚兼施终统台湾"],["l","p04.html","第四章 黑龙江上下之一河一溪 不可少弃之于俄罗斯"],["l","p05.html","第五章 三次亲征 平定噶尔丹之乱"],["l","p06.html","第六章 扶持达赖、班禅 整治西藏"],["l","p07.html","第七章 重视经济与民生"],["l","p08.html","第八章 严吏治 辨赏罚 源清则流洁"],["l","p09.html","第九章 选专才亲指挥 潜心治黄淮"],["l","p10.html","第十章 理学治国"],["l","p11.html","第十一章 尊教徒 学西方 重国格"],["l","p12.html","第十二章 多嗣的家庭和康熙离世"],["l","p13.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
