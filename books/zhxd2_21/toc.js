(function(){var D=[["l","p01.html","序言"],["l","p02.html","第一章 天朝型模的世界观"],["l","p03.html","第二章 什么是文化？"],["l","p04.html","第三章 文化的重要概念"],["l","p05.html","第四章 近代中国文化的基线"],["l","p06.html","第五章 中国社会文化的激变"],["l","p07.html","第六章 一个长久的论争"],["l","p08.html","第七章 保守的趋向及其批评"],["l","p09.html","第八章 自由主义的趋向"],["l","p10.html","第九章 西化的主张"],["l","p11.html","第十章 中体西用说"],["l","p12.html","第十一章 现代化的问题"],["l","p13.html","第十二章 民主与自由"],["l","p14.html","第十四章 道德的重建"],["l","p15.html","第十五章 知识分子的责任"],["l","p16.html","殷海光先生学术年表"],["l","p17.html","附录一 读殷海光著《中国文化的展望》"],["l","p18.html","附录二 有关《中国文化的展望》的几个问题——并答许倬云先生"],["l","p19.html","附录三 殷海光遗著《中国文化的展望》我评"],["l","p20.html","附录四 次经典、问题史阅读与中国新思想传统的形成——以《中国文化的展望》阅读问题为中心的讨论"],["l","p21.html","英汉对照表"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
