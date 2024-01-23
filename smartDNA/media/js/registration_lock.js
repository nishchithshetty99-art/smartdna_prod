$('#reglock').on('click', function(e) {
     
      $.ajax({
      url: "/reg_lock/",
      type: "GET",
      cache: "false",
      dataType: "json",
      success: function(data) {
          console.log("This is working fine");
          console.log(data.data);
          var x=document.getElementById("reglock");
         
          if (data.data=="True"){
              x.value = "Lock";
              }
          else {
              x.value = "UnLock";
           }
          console.log(data.data);   
       },
      error:function(xhr, ajaxOptions, thrownError) {
          console.log("this is error");
              location.reload();

       }
      });
        
});

$('#pre_reg_lock').on('click', function(e) {
    $.ajax({
        url: "/pre_reg_lock/",
        type: "GET",
        cache: "false",
        dataType: "json",
        success: function(data) {
            console.log("This is working fine");
            console.log(data.data);
            var x = document.getElementById("pre_reg_lock");
            if(data.data == "True"){
                x.value = "Lock";
            } else {
                x.value = "UnLock";
            }
            console.log(data.data);
        },
        error:function(xhr, ajaxOptions, thrownError) {
            console.log("This is error");
            location.reload();
        }
    });
});