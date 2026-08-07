商品信息：
productName：商品名称

productId：SPU ID

skcList键json里面的skcId:SKC ID

skuList json里面的skcList json的每一个spu货号及sku id 及properties品类：extCode  skuId   品类



活动申报价是在每个商品json中的skcList中的skuList中对应各个sku的sitePriceList下的activityPrice


活动类型：各spu下的activityThematicName和activityTypeName

场次共用活动库存：

提报：activityStock

剩余：remainingActivityStock


报名结果：

startDateStr：活动开始时间

endDateStr:活动结束时间


sessionStatus：报名状态     1表示未开始  3表示已结束  2表示进行中  4表示已退出（我们只需要拿到1和2的）
enrollStatus：  2表示报名驳回 / 报名失败  

商品根对象
├─ productName：商品名称
├─ productId：SPU ID
├─ activityThematicName：活动主题名
├─ activityTypeName：活动类型
├─ activityStock：场次活动总库存（共用）
├─ remainingActivityStock：剩余活动库存
├─ startDateStr：活动开始时间
├─ endDateStr：活动结束时间
├─ sessionStatus：报名状态【过滤：只保留 1(未开始)、2(进行中)】
└─ skcList [] 数组
   └─ skc对象
      ├─ skcId：SKC ID
      └─ skuList [] 数组
         └─ sku对象
            ├─ extCode：spu货号
            ├─ skuId：SKU ID
            ├─ properties：品类
            └─ sitePriceList []
               └─ sitePriceItem
                  └─ activityPrice：活动申报价



