let
 Source = Csv.Document(Web.Contents("https://yuqi-han.github.io/healthcare-cloud-data-platform/gold.csv"),[Delimiter=",",Encoding=65001]),
 Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
 Typed = Table.TransformColumnTypes(Headers,List.Transform(Table.ColumnNames(Headers),each {_,if List.Contains({"period","region","service"},_) then type text else if _="year" then Int64.Type else type number}),"en-US")
in
 Typed
