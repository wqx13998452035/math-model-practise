# Q1 最终方法说明

## 双光束干涉模型

设空气中入射角为 theta0，外延层折射率为 n(sigma)，折射角为 theta1。由 Snell 定律，

```text
sin(theta1) = sin(theta0) / n(sigma)
```

光在外延层中往返一次形成的光程差为

```text
Delta = 2 n(sigma) d cos(theta1)
      = 2 d sqrt(n(sigma)^2 - sin^2(theta0)).
```

在波数 sigma 下，相位差为

```text
phi(sigma) = 2 pi sigma Delta + phi_r,
```

其中 phi_r 为界面反射附加相位。相邻同类极值的相位差为 2 pi，因此若两个相邻极值波数为 sigma_i 与 sigma_{i+1}，有

```text
2 d [ alpha(sigma_{i+1}) sigma_{i+1}
    - alpha(sigma_i) sigma_i ] = 1,
alpha(sigma)=sqrt(n(sigma)^2 - sin^2(theta0)).
```

当相邻区间内折射率变化较缓慢时，取中点近似：

```text
d = 1 / [ 2 alpha(sigma_mid) Delta sigma ],
sigma_mid = (sigma_i + sigma_{i+1}) / 2.
```

若 d 以微米表示、sigma 以 cm^-1 表示，则

```text
d_um = 10000 / [ 2 alpha(sigma_mid) Delta sigma ].
```

## 折射率设置

SiC 采用 4H-SiC 普通光 Sellmeier 近似，lambda 单位为 um：

```text
n^2 = 1 + 0.20075 lambda^2/(lambda^2+12.07224)
        + 5.54861 lambda^2/(lambda^2-0.02641)
        + 35.65066 lambda^2/(lambda^2-1268.24708).
```

Si 在本题中采用中红外弱色散近似 n=3.42。由于题目附件未给载流子浓度，Drude 自由载流子修正不作为主模型参数，而在可靠性分析中讨论其系统误差影响。

