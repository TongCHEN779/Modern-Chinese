(function(){var D=[["l","p001.html","乌托邦的追寻与幻灭（白先勇）"],["l","p002.html","《尹县长》新版自序"],["l","p003.html","晶晶的生日"],["l","p004.html","耿尔在北京"],["l","p005.html","尹县长"],["l","p006.html","值夜"],["l","p007.html","查户口"],["l","p008.html","任秀兰"],["g","附录"],["l","p009.html","《尹县长》初版自序"],["l","p010.html","写在《尹县长》出版后"],["l","p011.html","陈若曦的旅程（叶维廉）"],["l","p012.html","《尹县长》相关评论索引"],["l","p013.html","陈若曦和她的《尹县长》（应凤凰）"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
