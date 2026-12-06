(function(){var D=[["l","p01.html","引言"],["g","第一编 华侨社区：传统的生活方式及其变迁"],["l","p02.html","第一章 环境"],["l","p03.html","第二章 社会变迁的原素"],["g","第二编 社会变迁的一个原素：移民的影响"],["l","p04.html","第三章 生计"],["l","p05.html","第四章 衣食住"],["l","p06.html","第五章 家庭与婚姻"],["l","p07.html","第六章 社会觉悟"],["l","p08.html","第七章 教育"],["l","p09.html","第八章 卫生与娱乐"],["l","p10.html","第九章 信仰"],["l","p11.html","附录：表格"],["l","p12.html","陈达先生学术年表"],["l","p13.html","《南洋华侨与闽粤社会》导读"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
